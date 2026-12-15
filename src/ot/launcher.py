"""Global launcher for Open Tasks."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
from typing import List, Optional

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


def requested_version(args: List[str]) -> Optional[str]:
    """Return X for `init --version X` / `upgrade --version X`, else None."""
    idx = _find_subcommand(args)
    if idx is None or args[idx] not in ("init", "upgrade"):
        return None
    value = _option_value(args[idx + 1 :], ("--version", "-v"))
    return value.strip().lstrip("v") if value else None


def _running_version() -> str:
    from ot.installation import _running_version as running_version, _running_zipapp

    return running_version(_running_zipapp())


def dispatch_to_version(version: str, args: List[str]) -> int:
    """Run `args` with Open Tasks `version`, fetching it into ~/.ot/versions/ if needed."""
    from ot.version import is_valid_version

    if not is_valid_version(version):
        print(f"Error: '{version}' is not a valid Open Tasks version.", file=sys.stderr)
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


def run_launcher(args: Optional[List[str]] = None, start_dir: Optional[Path | str] = None) -> int:
    """Main entry point for the global `ot` launcher (and every packaged zipapp)."""
    if args is None:
        args = sys.argv[1:]

    from ot.cli import main as cli_main

    # `init --version X` / `upgrade --version X` always run with X's own code,
    # inside or outside a project, so X writes its own binary and wrappers.
    wanted = requested_version(args)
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
        return 0

    proj_root = find_project_root(effective_start_dir)
    sub_idx = _find_subcommand(args)

    # No project, `init` without --version, `completion` (a version-independent
    # setup script), or bare help: run this launcher's own code
    if not proj_root or sub_idx is None or args[sub_idx] in ("init", "completion"):
        return cli_main(args)

    # Shell completion: prefer the project's installed version so completions
    # match it, but never download during a keypress, stay silent, and fall
    # back to this launcher's own completer if that version is missing or
    # predates `__complete`.
    if args[sub_idx] == "__complete":
        project_bin = find_project_binary(proj_root)
        if project_bin and not _is_running_binary(project_bin):
            env = dict(os.environ, OT_PROJECT_BINARY_ACTIVE="1")
            res = subprocess.run(
                [sys.executable, str(project_bin), *args],
                env=env, capture_output=True, text=True,
            )
            if res.returncode == 0:
                sys.stdout.write(res.stdout)
                return 0
        return cli_main(args)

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
