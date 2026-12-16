---
id: 773c5778-f2da-431b-8473-d902b75647ae
title: ot upgrade overwrites the target of a symlinked global launcher
type: bug
status: planned
size: small
created_at: 2026-12-16T02:00:26.800629+00:00
author:
  name: Tom Hicks
  email: headhunter3@gmail.com
tags:
  - bug
---

# ot upgrade overwrites the target of a symlinked global launcher

## Problem Summary

`update_global_launcher` (in `src/ot/upgrade.py`) calls `launcher.resolve()` and replaces the resolved file. When the global `ot` is a symlink, for example `~/.local/bin/ot -> ../../.ot/versions/0.4.0/ot.zipapp`, the upgrade writes the new zipapp into the symlink's target. That target is the cached copy of another version. The cache entry `versions/0.4.0/ot.zipapp` then holds the new version. Anything that later asks for 0.4.0 (a pinned project installing from the cache, `ot --version 0.4.0`, completion, the highest-local-version fallback) silently runs the wrong code.

Introduced by `54dbcc` (unreleased before 0.5.0, so 0.5.0 is the first release that has it).

## Steps to Reproduce

1. Make `~/.local/bin/ot` a symlink to `~/.ot/versions/0.4.0/ot.zipapp`.
2. Run `ot upgrade --version 0.5.0` (or call `update_global_launcher("0.5.0", artifact)` with `OT_LAUNCHER_PATH` set to the symlink).
3. The symlink still points at `versions/0.4.0/ot.zipapp`, and `read_zipapp_version` on that file now returns `0.5.0`.

## Expected Behavior

The global launcher is only overwritten in place when it is a regular file. Upgrade never writes through a symlink:

- **Regular file:** replace it atomically, as today.
- **Symlink:** leave the file it points to untouched. Re-point the symlink at the target version's cached zipapp (`~/.ot/versions/<v>/ot.zipapp`, copying the artifact into the cache first if it is not already there). Swap the link atomically, and keep it relative if it was relative.
- **Anything else** (a non-zipapp `ot`, a directory, a broken link): leave it unchanged and say why, as for other non-Open Tasks launchers.

The existing rules still apply: never downgrade, respect `--dry-run` and `--no-launcher`, and a launcher problem is only a warning.

## Acceptance Criteria

- [ ] A symlinked launcher's target file is never modified by `ot upgrade`.
- [ ] A symlinked launcher is re-pointed at `versions/<v>/ot.zipapp`; a relative link stays relative.
- [ ] A regular-file launcher is still replaced in place.
- [ ] `--dry-run` with a symlinked launcher changes nothing and reports what it would do.
- [ ] Regression tests in temporary directories using `OT_LAUNCHER_PATH`, never the real `~/.local/bin/ot`.
- [ ] ADR-0015 amendment and CHANGELOG entry.
