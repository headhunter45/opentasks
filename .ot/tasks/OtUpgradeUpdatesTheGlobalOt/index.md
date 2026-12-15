---
id: 54dbcc21-69ef-4650-a1d1-9857c106461d
title: ot upgrade updates the global ot launcher
type: feature
status: planned
size: small
created_at: 2026-12-15T09:27:12.065433+00:00
author:
  name: Tom Hicks
  email: headhunter3@gmail.com
tags:
  - feature
---

# ot upgrade updates the global ot launcher

## Overview

`ot upgrade --version X` should also replace the global launcher with `X` when the installed launcher is an older zipapp. The global launcher is the zipapp `ot` that launched the command, or the `ot` on `PATH`, or `~/.local/bin/ot`. Outside a project, `ot upgrade --version X` updates only the launcher.

## Acceptance Criteria

- [ ] Launcher located via `OT_LAUNCHER_PATH`, `PATH`, or `~/.local/bin/ot`.
- [ ] Replaced atomically only if it is a zipapp whose version is older than X; never downgraded; non-zipapp `ot` (e.g. pip entry point) left alone with a note.
- [ ] `ot upgrade --version X` outside a project updates only the launcher.
- [ ] `--no-launcher` skips updating the launcher.
- [ ] Tests cover upgrade, no-downgrade, and skip cases.
