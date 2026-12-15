"""Helpers for tests that simulate published Open Tasks releases."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from ot.packaging import build_zipapp_artifact

SRC_DIR = Path(__file__).resolve().parent.parent / "src"


def build_marked_zipapp(output: Path, version: str) -> str:
    """Build a zipapp whose generated oat / oat.bat carry a `built-by <version>` marker.

    Lets tests prove *which* version's code wrote a project's wrapper scripts.
    Returns the artifact's SHA-256.
    """
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "src"
        shutil.copytree(SRC_DIR / "ot", src / "ot", ignore=shutil.ignore_patterns("__pycache__"))
        inst = src / "ot" / "installation.py"
        text = inst.read_text(encoding="utf-8")
        text = text.replace(
            'WRAPPER_SCRIPT_SH = """#!/usr/bin/env bash\n',
            f'WRAPPER_SCRIPT_SH = """#!/usr/bin/env bash\n# built-by {version}\n',
            1,
        ).replace(
            'WRAPPER_SCRIPT_BAT = """@echo off\n',
            f'WRAPPER_SCRIPT_BAT = """@echo off\nrem built-by {version}\n',
            1,
        )
        inst.write_text(text, encoding="utf-8")
        return build_zipapp_artifact(src, output, version).sha256


def publish_release(releases_root: Path, version: str) -> Path:
    """Publish a marked release under `releases_root/v<version>/` like GitHub Releases."""
    rdir = releases_root / f"v{version}"
    art = rdir / f"ot-{version}.zipapp"
    sha = build_marked_zipapp(art, version)
    (rdir / "SHA256SUMS").write_text(f"{sha}  ot-{version}.zipapp\n", encoding="utf-8")
    return art
