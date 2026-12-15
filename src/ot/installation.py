"""Project initialization and tool installation for Open Tasks."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import zipfile
from typing import Any, Dict, Optional

from ot import __version__ as DEFAULT_LAUNCHER_VERSION
from ot.config import DEFAULT_CONFIG
from ot.packaging import ReleaseManifest, build_zipapp_artifact, compute_sha256
from ot.templates import install_default_templates
from ot.version import is_valid_version


WRAPPER_SCRIPT_SH = """#!/usr/bin/env bash
set -euo pipefail
PROJ_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

VERSION="$(python3 -c '
import json, pathlib
cfg = pathlib.Path("'"${PROJ_ROOT}"'") / ".ot" / "config.json"
if cfg.is_file():
    try:
        print(json.loads(cfg.read_text(encoding="utf-8")).get("system", {}).get("toolVersion", "") or "")
    except Exception:
        pass
' 2>/dev/null || true)"

if [ -n "$VERSION" ]; then
    BIN="${PROJ_ROOT}/.ot/bin/${VERSION}/ot.zipapp"
    if [ ! -f "$BIN" ]; then
        # Install the configured version (cache, then GitHub Releases). Failure
        # is fatal: never fall back to running a different version.
        python3 - "$PROJ_ROOT" "$VERSION" <<'PYEOF' || exit 1
import hashlib, json, os, pathlib, re, shutil, sys, tempfile, urllib.request

proj_root = pathlib.Path(sys.argv[1]).resolve()
version = sys.argv[2].strip().lstrip("v")

def fail(msg):
    print(f"Error: {msg}", file=sys.stderr)
    sys.exit(1)

if not re.match(r"^\\d+\\.\\d+\\.\\d+(?:-[0-9A-Za-z.-]+)?(?:\\+[0-9A-Za-z.-]+)?$", version):
    fail(f"Configured toolVersion '{version}' in .ot/config.json is not a valid version. "
         "Run `ot upgrade --version <version>` to repair it.")

src_dir = proj_root / "src"
if (src_dir / "ot").is_dir():
    sys.path.insert(0, str(src_dir))
    from ot.launcher import LauncherError, resolve_project_binary
    try:
        resolve_project_binary(proj_root)
    except LauncherError as e:
        fail(str(e))
    sys.exit(0)

user_home = pathlib.Path(os.getenv("OT_USER_HOME") or "~/.ot").expanduser().resolve()
cached_zip = user_home / "versions" / version / "ot.zipapp"
dest_dir = proj_root / ".ot" / "bin" / version

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()

try:
    if not cached_zip.is_file():
        base_url = (os.getenv("OT_RELEASE_BASE_URL") or f"https://github.com/{os.getenv('OT_GITHUB_REPO', 'headhunter45/opentasks')}/releases/download").rstrip("/")
        art_url = f"{base_url}/v{version}/ot-{version}.zipapp"
        sums_url = f"{base_url}/v{version}/SHA256SUMS"
        with tempfile.TemporaryDirectory() as td:
            tmp_bin = pathlib.Path(td) / f"ot-{version}.zipapp"
            with urllib.request.urlopen(art_url, timeout=15) as r:
                tmp_bin.write_bytes(r.read())
            actual_sha = sha256_file(tmp_bin)
            try:
                with urllib.request.urlopen(sums_url, timeout=15) as r:
                    for line in r.read().decode("utf-8", errors="replace").splitlines():
                        parts = line.strip().split()
                        if len(parts) >= 2 and pathlib.Path(parts[1].lstrip("*")).name in (f"ot-{version}.zipapp", "ot.zipapp"):
                            if parts[0].lower() != actual_sha.lower():
                                raise ValueError(f"Checksum mismatch for v{version}")
                            break
            except ValueError:
                raise
            except Exception:
                pass
            try:
                cached_zip.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(tmp_bin, cached_zip)
                (cached_zip.parent / "ot-manifest.json").write_text(json.dumps({"version": version, "sha256": actual_sha}, indent=2), encoding="utf-8")
            except OSError:
                cached_zip = dest_dir / "ot.zipapp"
                dest_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(tmp_bin, cached_zip)

    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_zip = dest_dir / "ot.zipapp"
    if cached_zip.resolve() != dest_zip.resolve():
        shutil.copy2(cached_zip, dest_zip)
    dest_zip.chmod(0o755)
    (dest_dir / "ot-manifest.json").write_text(
        json.dumps({"version": version, "sha256": sha256_file(dest_zip), "artifact_name": "ot.zipapp"}, indent=2),
        encoding="utf-8",
    )
except Exception as e:
    fail(f"Open Tasks v{version} (configured in .ot/config.json) is not available: {e}")
PYEOF
    fi
    if [ ! -f "$BIN" ]; then
        echo "Error: Open Tasks v${VERSION} is not installed at ${BIN}." >&2
        exit 1
    fi
    exec python3 "$BIN" "$@"
fi

LEGACY_BIN="${PROJ_ROOT}/.ot/bin/ot.zipapp"
if [ -f "$LEGACY_BIN" ]; then
    exec python3 "$LEGACY_BIN" "$@"
else
    exec ot "$@"
fi
"""

WRAPPER_SCRIPT_BAT = """@echo off
setlocal
set "PROJ_ROOT=%~dp0"
set "OT_VER="
for /f "delims=" %%v in ('python -c "import json,pathlib; p=pathlib.Path(r'%PROJ_ROOT%.ot\\config.json'); print(json.loads(p.read_text()).get('system',{}).get('toolVersion','') if p.is_file() else '')" 2^>nul') do set "OT_VER=%%v"
if defined OT_VER (
    if exist "%PROJ_ROOT%.ot\\bin\\%OT_VER%\\ot.zipapp" (
        python "%PROJ_ROOT%.ot\\bin\\%OT_VER%\\ot.zipapp" %*
        exit /b
    )
    rem The global launcher downloads and runs the configured version, or fails clearly.
    where ot >nul 2>nul
    if errorlevel 1 (
        echo Error: Open Tasks v%OT_VER% is not installed in .ot\\bin\\%OT_VER%\\ and no global 'ot' launcher was found to download it. 1>&2
        exit /b 1
    )
    ot -C "%PROJ_ROOT%." %*
    exit /b
)
set "BIN=%PROJ_ROOT%.ot\\bin\\ot.zipapp"
if exist "%BIN%" (
    python "%BIN%" %*
) else (
    ot %*
)
exit /b %ERRORLEVEL%
"""


def _running_zipapp() -> Optional[Path]:
    """Return the on-disk archive if ``ot`` is executing from inside a .zipapp.

    When distributed as a .zipapp (e.g. the globally installed
    ``~/.local/bin/ot``, or a project's ``.ot/bin/ot.zipapp``), the ``ot``
    modules are served by ``zipimport`` and there is no ``src/ot`` tree on
    disk beside the binary. Detecting this lets ``init`` install the project
    binary by copying the running artifact instead of trying to rebuild from a
    source tree that isn't present next to it.
    """
    import sys

        # A packaged ``ot`` is served by ``zipimport.ZipImporter``, whose
        # ``.archive`` attribute is the on-disk archive path we can copy.
    ot_module = sys.modules.get("ot")
    if ot_module is not None:
        loader = getattr(ot_module, "__loader__", None)
        archive = getattr(loader, "archive", None)
        if archive:
            return Path(archive)

        # The program we launched as, if it is a zip/zipapp (content check, so the
    # extension/name is irrelevant: covers the extensionless global `ot`).
    argv0 = sys.argv[0] if sys.argv else ""
    if argv0 and os.path.isfile(argv0) and zipfile.is_zipfile(argv0):
        return Path(argv0)
    return None


def _install_running_artifact(
    archive: Path, out_zipapp: Path, version: str
) -> Path:
    """Copy the running .zipapp into the project's .ot/bin/ and write its manifest."""
    archive = Path(archive)
    out_zipapp = Path(out_zipapp)

    shutil.copy2(archive, out_zipapp)
    if os.access(archive, os.X_OK):
        out_zipapp.chmod(0o755)

        # Mirror the manifest shape build_zipapp_artifact writes so that
    # discover_installed_version / version validation behave identically.
    from ot.models import now_iso  # local import: avoid a module-level cycle
    manifest = ReleaseManifest(
        version=version,
        build_date=now_iso(),
        sha256=compute_sha256(out_zipapp),
        artifact_name=out_zipapp.name,
    )
    manifest_path = out_zipapp.parent / f"{out_zipapp.stem}-manifest.json"
    manifest_path.write_text(json.dumps(manifest.to_dict(), indent=2), encoding="utf-8")
    return out_zipapp


def _running_version(archive: Optional[Path] = None) -> str:
    """Return the version of the running ``ot`` (from its archive when packaged)."""
    if archive is not None:
        from ot.packaging import read_zipapp_version
        baked = read_zipapp_version(archive)
        if baked:
            return baked
    return DEFAULT_LAUNCHER_VERSION


def _release_artifact_for(version: str, archive: Optional[Path]) -> Optional[Path]:
    """Return the release artifact to install for `version`, or None to copy the running zipapp.

    Raises if `version` differs from the running zipapp and cannot be obtained.
    """
    if archive is None or _running_version(archive) == version:
        return None
    from ot.upgrade import fetch_version_artifact  # avoid import cycle
    return fetch_version_artifact(version)


def install_project_binary(
    project_root: Path,
    version: str,
    src_dir: Optional[Path | str] = None,
) -> Path:
    """Install Open Tasks executable zipapp and manifest into .ot/bin/<version>/.

    Resolution order:
      1. An explicit ``src_dir`` builds the artifact from that source tree.
      2. If ``ot`` is running from a distributed .zipapp, that very artifact is
         copied into the project — the running binary *is* the source, so no
         source tree needs to exist beside it.
      3. Otherwise (a developer source checkout) the local ``src/ot`` tree is
         discovered and built.
    """
    bin_dir = project_root / ".ot" / "bin" / version
    bin_dir.mkdir(parents=True, exist_ok=True)
    out_zipapp = bin_dir / "ot.zipapp"

    # 1. Explicit source directory always wins: build from source.
    if src_dir:
        build_zipapp_artifact(src_dir, out_zipapp, version)
        return out_zipapp

    # 2. Running as a distributed .zipapp: copy the running artifact itself,
    #    but only when it *is* the requested version. Otherwise install the
    #    genuine release artifact for `version` (cache, mirror or download) so
    #    the project never runs a binary mislabeled as another version.
    archive = _running_zipapp()
    if archive is not None:
        release_artifact = _release_artifact_for(version, archive)
        if release_artifact is None:
            return _install_running_artifact(archive, out_zipapp, version)
        from ot.upgrade import install_artifact_to_project_bin  # avoid import cycle
        return install_artifact_to_project_bin(project_root, version, release_artifact)

    # 3. Developer source checkout: locate the package and build.
    candidate = Path(__file__).resolve().parent.parent
    if (candidate / "ot").is_dir():
        src_dir = candidate
    else:
        src_dir = Path(__file__).resolve().parent.parent.parent / "src"
    if not (src_dir / "ot").is_dir():
        raise FileNotFoundError(
            f"Cannot locate the 'ot' source package to build a project binary "
            f"from {src_dir}. Install 'ot' so the global binary ships as a "
            f".zipapp, or pass --src-dir."
        )

    build_zipapp_artifact(src_dir, out_zipapp, version)
    return out_zipapp


def _ensure_gitignore_entry(project_root: Path) -> None:
    """Ensure .ot/bin/ is ignored in the project's .gitignore file."""
    gitignore_path = project_root / ".gitignore"
    accepted_entries = {
        ".ot/bin",
        ".ot/bin/",
        ".ot/bin/*",
        "/.ot/bin",
        "/.ot/bin/",
        "/.ot/bin/*",
    }
    if gitignore_path.is_file():
        content = gitignore_path.read_text(encoding="utf-8")
        existing_lines = {
            line.strip()
            for line in content.splitlines()
            if line.strip() and not line.strip().startswith("#")
        }
        if existing_lines & accepted_entries:
            return
        prefix = "" if (not content or content.endswith("\n")) else "\n"
        gitignore_path.write_text(f"{content}{prefix}.ot/bin/\n", encoding="utf-8")
    else:
        gitignore_path.write_text(".ot/bin/\n", encoding="utf-8")


def init_project(
    target_dir: Path | str,
    project_name: Optional[str] = None,
    version: Optional[str] = None,
    description: str = "",
    install_binary: bool = True,
    create_wrappers: bool = True,
) -> Dict[str, Any]:
    """Initialize a new Open Tasks project in target_dir."""
    root = Path(target_dir).resolve()

    tool_version = version or DEFAULT_LAUNCHER_VERSION
    if not is_valid_version(tool_version):
        raise ValueError(f"Invalid version for initialization: '{tool_version}'")

    # Obtain the requested version's artifact *before* writing anything so an
    # unavailable version fails cleanly instead of leaving a half-made project.
    if install_binary:
        _release_artifact_for(tool_version, _running_zipapp())

    ot_dir = root / ".ot"
    ot_dir.mkdir(parents=True, exist_ok=True)

    # 1. Create directory structure
    for sub in ["tasks", "meetings", "templates", "bin"]:
        (ot_dir / sub).mkdir(parents=True, exist_ok=True)

    # Ensure .ot/bin/ is ignored by git
    _ensure_gitignore_entry(root)

    proj_name = project_name or root.name

    # 2. Generate .ot/config.json
    config_data = json.loads(json.dumps(DEFAULT_CONFIG))
    config_data["system"]["toolVersion"] = tool_version
    config_data["project"]["name"] = proj_name
    config_data["project"]["description"] = description

    config_path = ot_dir / "config.json"
    if not config_path.exists():
        config_path.write_text(json.dumps(config_data, indent=2), encoding="utf-8")

    # 3. Install default templates
    templates_count = install_default_templates(root)

    # 4. Install project binary
    binary_path = None
    if install_binary:
        binary_path = install_project_binary(root, tool_version)

    # 5. Create wrapper scripts
    if create_wrappers:
        oat = root / "oat"
        if not oat.exists():
            oat.write_text(WRAPPER_SCRIPT_SH, encoding="utf-8")
            oat.chmod(0o755)
        oat_bat = root / "oat.bat"
        if not oat_bat.exists():
            oat_bat.write_text(WRAPPER_SCRIPT_BAT, encoding="utf-8")

    return {
        "project_root": root,
        "name": proj_name,
        "version": tool_version,
        "templates_count": templates_count,
        "binary_path": binary_path,
    }
