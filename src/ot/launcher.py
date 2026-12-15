"""Global launcher for Open Tasks."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
from typing import List, Optional, Tuple

from ot.config import load_config, load_json_file
from ot.discovery import find_project_root


def find_project_binary(project_root: Path, version: Optional[str] = None) -> Optional[Path]:
    """Find the project-installed Open Tasks executable beneath .ot/bin/<version>/."""
    cfg_ver = version if version is not None else get_configured_version(project_root)
    if cfg_ver:
        ver_candidates = [
            project_root / ".ot" / "bin" / cfg_ver / "ot.zipapp",
            project_root / ".ot" / "bin" / cfg_ver / "ot.py",
            project_root / ".ot" / "bin" / cfg_ver / "ot",
        ]
        for c in ver_candidates:
            if c.is_file():
                return c

        # Check legacy flat .ot/bin/ only if its manifest matches cfg_ver (or no manifest exists)
        legacy_manifest = project_root / ".ot" / "bin" / "ot-manifest.json"
        if legacy_manifest.is_file():
            try:
                if load_json_file(legacy_manifest).get("version") != cfg_ver:
                    return None
            except Exception:
                return None

    candidates = [
        project_root / ".ot" / "bin" / "ot.zipapp",
        project_root / ".ot" / "bin" / "ot.py",
        project_root / ".ot" / "bin" / "ot",
    ]
    for c in candidates:
        if c.is_file():
            return c
    return None


class LauncherError(RuntimeError):
    """Raised when the launcher cannot obtain the Open Tasks version it must run."""


def resolve_project_binary(project_root: Path) -> Optional[Path]:
    """Return the binary for the project's configured version, installing it if needed.

    If `system.toolVersion` in `.ot/config.json` is not yet installed in
    `.ot/bin/<version>/`, checks the `~/.ot/versions/<version>/` cache first,
    downloads from GitHub Releases (with SHA256SUMS verification) if not cached,
    and installs it into `.ot/bin/<version>/`.

    Returns None only when no version is configured and no legacy binary exists.
    Raises LauncherError when the configured version is invalid or unavailable,
    so callers never silently run a different version than the project asks for.
    """
    cfg_ver = get_configured_version(project_root)
    if not cfg_ver:
        return find_project_binary(project_root)

    from ot.version import is_valid_version

    if not is_valid_version(cfg_ver):
        raise LauncherError(
            f"Configured toolVersion '{cfg_ver}' in {project_root / '.ot' / 'config.json'} "
            "is not a valid version. Run `ot upgrade --version <version>` to repair it."
        )

    versioned_bin = project_root / ".ot" / "bin" / cfg_ver / "ot.zipapp"
    if versioned_bin.is_file():
        return versioned_bin

    # A legacy flat binary whose manifest matches the configured version
    existing = find_project_binary(project_root, cfg_ver)
    if existing is not None:
        return existing

    from ot.upgrade import fetch_version_artifact, install_artifact_to_project_bin

    try:
        artifact = fetch_version_artifact(cfg_ver)
        return install_artifact_to_project_bin(project_root, cfg_ver, artifact)
    except Exception as e:
        raise LauncherError(
            f"Open Tasks v{cfg_ver} (configured in .ot/config.json) is not available: {e}"
        ) from e


def ensure_project_binary(project_root: Path) -> Optional[Path]:
    """Backward-compatible wrapper around resolve_project_binary that warns instead of raising."""
    try:
        return resolve_project_binary(project_root)
    except LauncherError as e:
        print(f"Error: {e}", file=sys.stderr)
        return None


def get_configured_version(project_root: Path) -> Optional[str]:
    """Read system.toolVersion from .ot/config.json."""
    config_file = project_root / ".ot" / "config.json"
    if not config_file.is_file():
        return None
    try:
        data = load_json_file(config_file)
        return data.get("system", {}).get("toolVersion")
    except Exception:
        return None


# Set when the launcher hands a command to a specific version's zipapp. The
# receiving process runs the command itself instead of dispatching again.
DISPATCHED_VERSION_ENV = "OT_DISPATCHED_VERSION"
# Path of the user's global `ot` launcher, passed down so a dispatched
# `ot upgrade` can find (and update) it.
LAUNCHER_PATH_ENV = "OT_LAUNCHER_PATH"


def launch_project_binary(
    binary_path: Path, args: List[str], extra_env: Optional[dict] = None
) -> int:
    """Execute a packaged Open Tasks zipapp with python3."""
    cmd = [sys.executable, str(binary_path), *args]
    env = dict(os.environ)
    env["OT_PROJECT_BINARY_ACTIVE"] = "1"
    launcher = _global_launcher_path()
    if launcher is not None and LAUNCHER_PATH_ENV not in env:
        env[LAUNCHER_PATH_ENV] = str(launcher)
    if extra_env:
        env.update(extra_env)
    res = subprocess.run(cmd, env=env)
    return res.returncode


def _global_launcher_path() -> Optional[Path]:
    """Return the running zipapp if it is a user-installed launcher (not a project/cached binary)."""
    from ot.installation import _running_zipapp

    archive = _running_zipapp()
    if archive is None:
        return None
    try:
        resolved = archive.resolve()
    except OSError:
        return None
    # Project binaries live in .ot/bin/ and cached releases in ~/.ot/versions/
    # (or $OT_USER_HOME/versions/); neither is the user's launcher.
    if ".ot" in resolved.parts:
        return None
    user_home = os.getenv("OT_USER_HOME")
    if user_home:
        try:
            resolved.relative_to(Path(user_home).expanduser().resolve())
            return None
        except ValueError:
            pass
    return resolved


def _is_running_binary(binary_path: Path) -> bool:
    """Return True if the current process is already executing `binary_path`."""
    try:
        target = binary_path.resolve()
    except OSError:
        return False

    argv0 = sys.argv[0] if sys.argv else ""
    if argv0:
        try:
            if Path(argv0).resolve() == target:
                return True
        except OSError:
            pass

    ot_module = sys.modules.get("ot")
    if ot_module is not None:
        loader = getattr(ot_module, "__loader__", None)
        archive = getattr(loader, "archive", None)
        if archive:
            try:
                if Path(archive).resolve() == target:
                    return True
            except OSError:
                pass
    return False


def _extract_project_dir(args: List[str]) -> Optional[str]:
    """Extract -C / --project-dir from CLI args if present."""
    for i, arg in enumerate(args):
        if arg in ("-C", "--project-dir") and i + 1 < len(args):
            return args[i + 1]
        if arg.startswith("--project-dir="):
            return arg.split("=", 1)[1]
    return None


_GLOBAL_OPTS_WITH_VALUE = ("-C", "--project-dir", "--width")


def _find_subcommand(args: List[str]) -> Optional[int]:
    """Return the index of the first subcommand, skipping top-level options."""
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in _GLOBAL_OPTS_WITH_VALUE:
            i += 2
            continue
        if arg.startswith("-"):
            i += 1
            continue
        return i
    return None


def _option_value(args: List[str], names: tuple) -> Optional[str]:
    """Return the value of the first option in `names` (supports `--opt value` and `--opt=value`)."""
    for i, arg in enumerate(args):
        if arg in names and i + 1 < len(args):
            return args[i + 1]
        for name in names:
            if name.startswith("--") and arg.startswith(name + "="):
                return arg.split("=", 1)[1]
    return None


# Subcommands whose `--version X` / `-v X` selects the Open Tasks version that runs them.
VERSIONED_SUBCOMMANDS = ("init", "upgrade", "completion")
# `ot completion` first shipped in this release.
COMPLETION_MIN_VERSION = (0, 4, 1)


def requested_version(args: List[str]) -> Optional[str]:
    """Return X for `init|upgrade|completion --version X`, else None."""
    idx = _find_subcommand(args)
    if idx is None or args[idx] not in VERSIONED_SUBCOMMANDS:
        return None
    value = _option_value(args[idx + 1 :], ("--version", "-v"))
    return value.strip().lstrip("v") if value else None


def resolve_requested_version(args: List[str]) -> Tuple[Optional[str], List[str]]:
    """Return (version, args) for a versioned subcommand, resolving partial versions.

    `--version X` / `--version X.Y` (and `upgrade --latest`) resolve to the
    newest matching stable release, and `args` is rewritten to name that full
    version, so the version it is dispatched to never has to resolve it again
    (or even know about `--latest`). Prints `Resolved X -> X.Y.Z` to stderr.
    Raises on resolution failure.
    """
    idx = _find_subcommand(args)
    if idx is None or args[idx] not in VERSIONED_SUBCOMMANDS:
        return None, args
    rest = args[idx + 1 :]
    latest = args[idx] == "upgrade" and "--latest" in rest
    value = requested_version(args)
    if latest and value is not None:
        return None, args  # argparse reports the conflict
    spec = "latest" if latest else value
    if spec is None:
        return None, args

    from ot.upgrade import is_version_spec, resolve_version_spec

    if not is_version_spec(spec):
        return spec, args  # a full (or invalid) version: used exactly as written
    mirror = _option_value(rest, ("--mirror", "-m"))
    resolved, note = resolve_version_spec(spec, mirror_dir=mirror)
    if note:
        print(f"Warning: {note}", file=sys.stderr)
    label = "--latest" if latest else spec
    print(f"Resolved {label} -> {resolved}", file=sys.stderr)

    new_rest: List[str] = []
    i = 0
    while i < len(rest):
        arg = rest[i]
        if arg == "--latest" and latest:
            i += 1
            continue
        if arg in ("--version", "-v") and i + 1 < len(rest):
            new_rest += [arg, resolved]
            i += 2
            continue
        if arg.startswith("--version="):
            new_rest.append(f"--version={resolved}")
            i += 1
            continue
        new_rest.append(arg)
        i += 1
    if latest:
        new_rest += ["--version", resolved]
    return resolved, args[: idx + 1] + new_rest


def _running_version() -> str:
    from ot.installation import _running_version as running_version, _running_zipapp

    return running_version(_running_zipapp())


def _versions_cache_dir() -> Path:
    """Return ~/.ot/versions (or $OT_USER_HOME/versions) without creating it."""
    return Path(os.getenv("OT_USER_HOME") or "~/.ot").expanduser() / "versions"


def cached_versions() -> List[Tuple[str, Path]]:
    """Return (version, zipapp) for every valid version in ~/.ot/versions, highest first."""
    from functools import cmp_to_key
    from ot.version import compare_versions, is_valid_version

    home = _versions_cache_dir()
    if not home.is_dir():
        return []
    found = [
        (p.name, p / "ot.zipapp")
        for p in home.iterdir()
        if is_valid_version(p.name) and (p / "ot.zipapp").is_file()
    ]
    found.sort(key=cmp_to_key(lambda a, b: compare_versions(a[0], b[0])), reverse=True)
    return found


def highest_local_version() -> Tuple[str, Optional[Path]]:
    """Return the highest Open Tasks version available without downloading anything.

    Candidates are the running `ot` itself and every `~/.ot/versions/<v>/ot.zipapp`.
    Prereleases rank by normal semver precedence (0.5.0-rc.1 > 0.4.2, < 0.5.0).
    The path is None when the running `ot` is (one of) the highest.
    """
    from ot.version import compare_versions, is_valid_version

    best, best_path = _running_version(), None
    for version, path in cached_versions():
        if not is_valid_version(best) or compare_versions(version, best) > 0:
            best, best_path = version, path
        break  # cached_versions() is sorted, so only the first can win
    return best, best_path


def default_local_binary() -> Optional[Tuple[str, Path]]:
    """Return (version, zipapp) to run outside a project, or None to run this `ot` itself.

    A source checkout (not a zipapp) always runs its own code, so developers
    are never redirected away from the tree they are working on.
    """
    from ot.installation import _running_zipapp

    if _running_zipapp() is None:
        return None
    version, path = highest_local_version()
    if path is None or _is_running_binary(path):
        return None
    return version, path


def global_default_version() -> Optional[str]:
    """Return system.toolVersion from ~/.ot/config.json (the default outside a project), or None."""
    from ot.config import get_global_config_path

    path = get_global_config_path()
    if not path.is_file():
        return None
    try:
        system = load_json_file(path).get("system", {})
    except Exception:
        return None
    value = system.get("toolVersion") if isinstance(system, dict) else None
    if value is None:
        return None
    return str(value).strip().lstrip("v")


def default_binary(args: List[str], download: bool = True, quiet: bool = False) -> Optional[Tuple[str, Path]]:
    """Return (version, zipapp) to run outside a project, or None to run this `ot` itself.

    Uses the global default (`system.toolVersion` in ~/.ot/config.json),
    downloading it if needed and `download` is set. If that is unset,
    invalid, unavailable, or too old for the command, warns (unless `quiet`)
    and falls back to the highest version available locally.

    A source checkout always runs its own code, so developers are never
    redirected away from the tree they are working on.
    """
    from ot.installation import _running_zipapp

    if _running_zipapp() is None:
        return None

    def warn(message: str) -> None:
        if not quiet:
            print(f"Warning: {message}", file=sys.stderr)

    wanted = global_default_version()
    if wanted is not None:
        from ot.config import get_global_config_path
        from ot.version import is_valid_version

        where = f"system.toolVersion in {get_global_config_path()}"
        if not is_valid_version(wanted):
            warn(f"Ignoring invalid default version '{wanted}' ({where}).")
        elif _check_supports(wanted, args):
            warn(f"{_check_supports(wanted, args)} Ignoring the default version ({where}).")
        elif _running_version() == wanted:
            return None
        else:
            cached = _versions_cache_dir() / wanted / "ot.zipapp"
            if cached.is_file():
                return None if _is_running_binary(cached) else (wanted, cached)
            if download:
                from ot.upgrade import fetch_version_artifact

                try:
                    return wanted, fetch_version_artifact(wanted)
                except Exception as e:
                    warn(f"Default version {wanted} ({where}) is not available: {e}")

    return default_local_binary()


def _check_supports(version: str, args: List[str]) -> Optional[str]:
    """Return an error message if `version` predates the requested subcommand."""
    from ot.version import parse_semver

    idx = _find_subcommand(args)
    if idx is not None and args[idx] == "completion":
        if parse_semver(version)[:3] < COMPLETION_MIN_VERSION:
            minimum = ".".join(str(n) for n in COMPLETION_MIN_VERSION)
            return f"`ot completion` requires Open Tasks {minimum} or newer (requested {version})."
    return None


def dispatch_to_version(version: str, args: List[str]) -> int:
    """Run `args` with Open Tasks `version`, fetching it into ~/.ot/versions/ if needed."""
    from ot.version import is_valid_version

    if not is_valid_version(version):
        print(f"Error: '{version}' is not a valid Open Tasks version.", file=sys.stderr)
        return 1
    unsupported = _check_supports(version, args)
    if unsupported:
        print(f"Error: {unsupported}", file=sys.stderr)
        return 1

    from ot.upgrade import fetch_version_artifact

    idx = _find_subcommand(args) or 0
    mirror = _option_value(args[idx + 1 :], ("--mirror", "-m"))
    try:
        artifact = fetch_version_artifact(version, mirror_dir=mirror)
    except Exception as e:
        print(f"Error: Open Tasks v{version} is not available: {e}", file=sys.stderr)
        return 1
    return launch_project_binary(artifact, args, {DISPATCHED_VERSION_ENV: version})


def _run_completion(binary: Optional[Path], args: List[str], cli_main) -> int:
    """Answer a `__complete` request with `binary`, falling back to this `ot`.

    Stays silent, and falls back to this launcher's own completer if `binary`
    is missing, fails, or predates `__complete`.
    """
    if binary and not _is_running_binary(binary):
        env = dict(os.environ, OT_PROJECT_BINARY_ACTIVE="1")
        res = subprocess.run(
            [sys.executable, str(binary), *args],
            env=env, capture_output=True, text=True,
        )
        if res.returncode == 0:
            sys.stdout.write(res.stdout)
            return 0
    return cli_main(args)


def run_launcher(args: Optional[List[str]] = None, start_dir: Optional[Path | str] = None) -> int:
    """Main entry point for the global `ot` launcher (and every packaged zipapp)."""
    if args is None:
        args = sys.argv[1:]

    from ot.cli import main as cli_main

    # `init --version X` / `upgrade --version X` always run with X's own code,
    # inside or outside a project, so X writes its own binary and wrappers.
    try:
        wanted, args = resolve_requested_version(args)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    if wanted is not None:
        if os.environ.get(DISPATCHED_VERSION_ENV) == wanted or _running_version() == wanted:
            return cli_main(args)
        return dispatch_to_version(wanted, args)

    # If already delegated into a project binary, execute CLI directly
    if os.environ.get("OT_PROJECT_BINARY_ACTIVE") == "1":
        return cli_main(args)

    effective_start_dir = start_dir if start_dir is not None else _extract_project_dir(args)

    # Intercept top-level --version or version command
    if args and args[0] in ("--version", "-V", "version"):
        from ot import __version__
        print(f"Open Tasks Launcher v{__version__}")
        proj_root = find_project_root(effective_start_dir)
        if proj_root:
            cfg_v = get_configured_version(proj_root)
            bin_p = find_project_binary(proj_root)
            print(f"Project root:       {proj_root}")
            print(f"Configured version: {cfg_v or 'Not specified (using default)'}")
            print(f"Installed binary:   {bin_p or 'None (using fallback implementation)'}")
        else:
            from ot.config import get_global_config_path

            configured = global_default_version()
            if configured is not None:
                print(f"Default version:    {configured} (system.toolVersion in {get_global_config_path()})")
            else:
                default = default_local_binary()
                version = default[0] if default else __version__
                print(f"Default version:    {version} (highest available locally)")
        return 0

    proj_root = find_project_root(effective_start_dir)
    sub_idx = _find_subcommand(args)

    sub = args[sub_idx] if sub_idx is not None else None

    # Outside a project, and for `init` / `completion` without --version, run
    # the global default version (downloading it if needed), else the highest
    # version available locally.
    if not proj_root or sub in ("init", "completion"):
        if sub == "__complete":
            # Never download or print warnings during a keypress.
            default = default_binary(args, download=False, quiet=True)
            return _run_completion(default[1] if default else None, args, cli_main)
        default = default_binary(args)
        if default is not None and os.environ.get(DISPATCHED_VERSION_ENV) is None:
            version, path = default
            return launch_project_binary(path, args, {DISPATCHED_VERSION_ENV: version})
        return cli_main(args)

    # Bare help inside a project: this launcher's own code
    if sub is None:
        return cli_main(args)

    # Shell completion inside a project: prefer the project's installed
    # version so completions match it, but never download during a keypress.
    if sub == "__complete":
        project_bin = find_project_binary(proj_root)
        return _run_completion(project_bin, args, cli_main)

    # Run the project's configured version, downloading it if needed. An
    # invalid or unavailable configured version is an error, never a silent
    # fallback to whatever version this launcher happens to be.
    try:
        project_bin = resolve_project_binary(proj_root)
    except LauncherError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    if project_bin and not _is_running_binary(project_bin):
        return launch_project_binary(project_bin, args)

    # No configured version and no legacy binary: local / environment package implementation
    return cli_main(args)


if __name__ == "__main__":
    sys.exit(run_launcher())
