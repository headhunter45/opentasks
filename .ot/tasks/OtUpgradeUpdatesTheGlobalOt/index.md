---
id: 54dbcc21-69ef-4650-a1d1-9857c106461d
title: ot upgrade updates the global ot launcher
type: feature
status: completed
size: small
created_at: 2026-12-15T09:27:12.065433+00:00
updated_at: 2026-12-15T09:34:58.321164+00:00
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

## Comments

### Comment by Tom Hicks <headhunter3@gmail.com> on 2026-12-15T09:34:58.043027+00:00
<!-- comment-id: 514cebbf-1c3a-4668-a5b6-9bf5d1e7f017 -->

Implemented find_global_launcher/update_global_launcher and cmd_upgrade launcher step (--no-launcher, outside-project mode, source-checkout guard). Verified end-to-end in a sandbox: real 0.4.0 global + genuine 0.4.1 project upgrading to a simulated 0.4.2 updates project, wrappers and launcher.
