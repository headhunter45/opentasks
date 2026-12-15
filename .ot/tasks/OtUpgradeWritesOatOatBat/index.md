---
id: afeabad5-4335-4d87-aa83-4b1a596f9341
title: ot upgrade writes oat/oat.bat from the target version
type: feature
status: planned
size: small
created_at: 2026-12-15T09:27:11.891731+00:00
author:
  name: Tom Hicks
  email: headhunter3@gmail.com
tags:
  - feature
---

# ot upgrade writes oat/oat.bat from the target version

## Overview

When upgrading a project (for example 0.4.1 -> 0.4.2), the target version's code must perform the upgrade. That way the installed `.ot/bin/<X>/ot.zipapp` and the `oat` / `oat.bat` wrappers come from the target release, and any legacy `otw` / `otw.bat` files are removed. This only works if a 0.4.1 or newer binary or launcher runs the upgrade; releases up to 0.4.0 write their own wrappers.

## Acceptance Criteria

- [ ] `upgrade --version X` runs X's code (via the dispatch from `6c3bcb`) and X writes its own wrappers and binary.
- [ ] Re-running `upgrade --version <current>` repairs missing `oat` / `oat.bat` / binary instead of exiting early.
- [ ] Test: upgrading 0.4.1 -> newer via `./oat` yields wrappers produced by the newer version.
