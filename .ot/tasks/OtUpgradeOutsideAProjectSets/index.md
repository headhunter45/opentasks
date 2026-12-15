---
id: c21256ab-e8b2-4565-aac3-73d0b6d77593
title: ot upgrade outside a project sets the global default version
type: feature
status: completed
size: small
created_at: 2026-12-15T10:31:02.824736+00:00
updated_at: 2026-12-15T12:33:09.860182+00:00
author:
  name: Tom Hicks
  email: headhunter3@gmail.com
dependencies:
  - fd30b05f-f708-4f43-b1b9-26780f0e7929
tags:
  - feature
---

# ot upgrade outside a project sets the global default version

## Overview

`ot upgrade --version X` run outside a project writes `system.toolVersion = X` to `~/.ot/config.json` (from `fd30b0`), downloads X into `~/.ot/versions/`, and keeps updating the global launcher as `54dbcc` does. Inside a project, the behavior is unchanged: it updates `.ot/config.json`.

## Decisions to confirm

- Outside a project, does the downgrade rule apply to the global default? The proposal is to reject downgrades unless `--force` is passed, mirroring projects.
- `--dry-run` reports the planned change without writing.

## Acceptance Criteria

- [x] Outside a project, `ot upgrade --version X` sets the global default version and downloads X.
- [x] Inside a project, only `.ot/config.json` changes. The launcher update from `54dbcc` still applies in both places.
- [x] Downgrade and `--dry-run` behavior as decided above.
- [x] Tests, README, and ADR-0015 updated.

## Comments

### Comment by Tom Hicks <headhunter3@gmail.com> on 2026-12-15T12:33:09.548904+00:00
<!-- comment-id: f3f2ff55-c14d-4337-b960-73f80063dc11 -->

Implemented in src/ot/cli.py (_set_global_default_version / cmd_upgrade). Outside a project: validate X, refuse an older default unless --force, fetch X (unavailable -> exit 1, nothing written), set system.toolVersion in ~/.ot/config.json (or report under --dry-run), then update the launcher as in 54dbcc (--no-launcher still sets the default; a missing launcher is no longer an error). Inside a project unchanged. Note: projects refuse downgrades even with --force; the global default allows them with --force. --force is the same flag that skips the VCS safety check. Tests: TestUpgradeGlobalDefault in tests/test_version_dispatch.py. README and ADR-0015 updated.
