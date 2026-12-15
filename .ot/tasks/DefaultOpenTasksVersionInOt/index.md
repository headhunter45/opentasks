---
id: fd30b05f-f708-4f43-b1b9-26780f0e7929
title: Default Open Tasks version in ~/.ot/config.json
type: feature
status: planned
size: medium
created_at: 2026-12-15T10:31:02.669556+00:00
updated_at: 2026-12-15T10:31:24.718306+00:00
author:
  name: Tom Hicks
  email: headhunter3@gmail.com
dependencies:
  - 4c6380c7-3b8f-4c16-9d9c-90be434f514f
tags:
  - feature
---

# Default Open Tasks version in ~/.ot/config.json

## Overview

Add a user-level setting in `~/.ot/config.json` (or `$OT_USER_HOME/config.json`) for the Open Tasks version `ot` uses outside a project. If that version isn't installed, it is downloaded. If the download fails, `ot` falls back the normal way: it prints a warning and uses the highest locally available version from `4c6380`.

Resolution outside a project becomes: explicit `--version`, then the global default, then the highest local version, then the launcher's own code.

## Design notes

- `system.*` is a protected key namespace (it triggers a warning in the global config). The proposal is **`launcher.toolVersion`**.
- This config layer is already merged into each project's resolved config. The new key must not affect which version a project uses: inside a project, `.ot/config.json` `system.toolVersion` always wins.
- Ideally this can be set with `ot config set launcher.toolVersion X --global`.

## Acceptance Criteria

- [ ] `launcher.toolVersion` in the global config selects the version outside a project, downloading it if missing.
- [ ] Invalid or unavailable default produces a warning and the normal fallback, never a hard failure.
- [ ] Settable via `ot config set ... --global`, and the config schema export documents it.
- [ ] Ignored inside a project, with tests proving it.
- [ ] Tests, README, and ADR-0009 / ADR-0013 updated.
