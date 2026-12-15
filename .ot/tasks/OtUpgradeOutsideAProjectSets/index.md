---
id: c21256ab-e8b2-4565-aac3-73d0b6d77593
title: ot upgrade outside a project sets the global default version
type: feature
status: planned
size: small
created_at: 2026-12-15T10:31:02.824736+00:00
updated_at: 2026-12-15T10:31:25.093859+00:00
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

`ot upgrade --version X` run outside a project writes `launcher.toolVersion = X` to `~/.ot/config.json` (from `fd30b0`), downloads X into `~/.ot/versions/`, and keeps updating the global launcher as `54dbcc` does. Inside a project, the behavior is unchanged: it updates `.ot/config.json`.

## Decisions to confirm

- Outside a project, does the downgrade rule apply to the global default? The proposal is to reject downgrades unless `--force` is passed, mirroring projects.
- `--dry-run` reports the planned change without writing.

## Acceptance Criteria

- [ ] Outside a project, `ot upgrade --version X` sets the global default version and downloads X.
- [ ] Inside a project, only `.ot/config.json` changes. The launcher update from `54dbcc` still applies in both places.
- [ ] Downgrade and `--dry-run` behavior as decided above.
- [ ] Tests, README, and ADR-0015 updated.
