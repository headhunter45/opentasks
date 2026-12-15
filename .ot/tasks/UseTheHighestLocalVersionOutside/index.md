---
id: 4c6380c7-3b8f-4c16-9d9c-90be434f514f
title: Use the highest local version outside a project and add completion --version
type: feature
status: completed
size: medium
created_at: 2026-12-15T10:31:02.515602+00:00
updated_at: 2026-12-15T11:53:26.411134+00:00
author:
  name: Tom Hicks
  email: headhunter3@gmail.com
tags:
  - feature
---

# Use the highest local version outside a project and add completion --version

## Overview

Outside a project, `ot` should pick which Open Tasks version runs as follows:

1. An explicit `--version X` on `init` or `completion` runs X, downloading it if needed. `init` already does this (`6c3bcb`). `completion` gains `--version`.
2. With no version given, run the **highest version available locally**. That means the highest of the launcher itself and `~/.ot/versions/*/ot.zipapp`. This never downloads anything.

This covers commands run outside a project, `ot init` without `--version`, and `ot completion` without `--version`. Inside a project, the configured `system.toolVersion` still decides. The global default from `fd30b0` will slot in above step 2.

## Decisions to confirm

- Prereleases (`-rc.N`, `-dev`) count by normal semver precedence, so `0.5.0-rc.1` beats `0.4.2` but loses to `0.5.0`.
- `ot version` outside a project shows both the launcher version and the version that would be used.

## Acceptance Criteria

- [x] `ot completion bash|zsh --version X` emits the setup script from X (downloading X if needed). Unavailable X fails clearly.
- [x] With no version given, `init`, `completion`, and other commands outside a project run the highest locally available version, with no download.
- [x] Shared version-resolution helper in `src/ot/launcher.py` reused by later tasks (`fd30b0`, `c21256`, `595718`).
- [x] Dispatch guard (`OT_DISPATCHED_VERSION`) prevents loops.
- [x] Tests, README, and ADR-0009 updated.

## Comments

### Comment by Tom Hicks <headhunter3@gmail.com> on 2026-12-15T11:53:26.106423+00:00
<!-- comment-id: 5967adb5-173d-4a1e-a0ca-7a5e75a270e9 -->

Implemented in src/ot/launcher.py: cached_versions, highest_local_version and default_local_binary pick the highest of the launcher and ~/.ot/versions/* (semver precedence, no downloads); used outside a project and for init/completion without --version, including __complete. completion gains --version/-v (dispatched like init/upgrade; versions before 0.4.1 are rejected). ot version outside a project shows the default version. A source checkout always runs its own code. Tests in tests/test_version_dispatch.py (TestHighestLocalVersion); README and ADR-0009 updated.
