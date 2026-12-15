---
id: fd30b05f-f708-4f43-b1b9-26780f0e7929
title: Default Open Tasks version in ~/.ot/config.json
type: feature
status: completed
size: medium
created_at: 2026-12-15T10:31:02.669556+00:00
updated_at: 2026-12-15T12:26:00.038671+00:00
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

- **Decided:** use the same format as `.ot/config.json`, with `system.toolVersion` in `~/.ot/config.json`. Today `system.*` (`configSchemaVersion`, `toolVersion`) is protected and triggers a warning in the global config. This task allows `system.toolVersion` and `system.configSchemaVersion` there, while keeping the rest of `system` and `project` / `paths` protected.
- The global layer is merged into each project's resolved config. The project's own `.ot/config.json` `system.toolVersion` must always win, and a project with no `toolVersion` must not inherit the global one. The launcher already reads `.ot/config.json` directly, but `ot config get` and `ot check` need the same guarantee.
- Ideally this can be set with `ot config set system.toolVersion X --global`.

## Acceptance Criteria

- [x] `system.toolVersion` in the global config selects the version outside a project, downloading it if missing.
- [x] Invalid or unavailable default produces a warning and the normal fallback, never a hard failure.
- [x] Settable via `ot config set ... --global`, and the config schema export documents it.
- [x] Ignored inside a project, with tests proving it.
- [x] Tests, README, and ADR-0009 / ADR-0013 updated.

## Comments

### Comment by Tom Hicks <headhunter3@gmail.com> on 2026-12-15T12:25:59.744789+00:00
<!-- comment-id: 50c97cae-86a1-4552-a6e4-349627378b92 -->

Implemented: config.py allows system.toolVersion/configSchemaVersion in ~/.ot/config.json (GLOBAL_ALLOWED_KEYS, find_global_key_violations), strips the global toolVersion before merging into a project, and validates the value in config set. launcher.py: global_default_version + default_binary resolve --version > global default (downloaded if needed) > highest local > own code; invalid/unavailable/too-old defaults warn and fall back; __complete only uses a cached default, silently. ot check warns on an invalid global default; schema export documents toolVersion and fixes schemaVersion -> configSchemaVersion. Tests: TestGlobalToolVersion (test_config.py), TestGlobalDefaultVersion (test_version_dispatch.py). README, ADR-0009, ADR-0013 updated.
