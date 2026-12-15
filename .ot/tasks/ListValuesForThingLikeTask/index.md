---
id: d4bf6309-2072-4add-919d-1fa37bcb3714
title: List allowed values for task types, statuses, and sizes
type: feature
status: planned
size: small
created_at: 2026-12-15T06:52:50.685153+00:00
updated_at: 2026-12-15T10:04:52.132244+00:00
author:
  name: Tom Hicks
  email: headhunter3@gmail.com
---

# List allowed values for task types, statuses, and sizes

## Overview

Show the configured values (key, label, description) for WorkItem types, statuses, and sizes, as resolved from `.ot/config.json` (`workItem.types`, `workItem.statuses`, `workItem.sizes`) including project overrides.

Requested interface:

- `ot task --help --statuses` lists status values with their names and descriptions.
- `ot task --help --types` lists type values with their names and descriptions.
- `ot task --help --sizes` lists size values with their names and descriptions.

## Acceptance Criteria

- [ ] `--statuses`, `--types`, `--sizes` (combinable) print key, label, and description for each configured value.
- [ ] Values come from the resolved project config, so custom types/statuses/sizes appear.
- [ ] Plain `ot task --help` is unchanged, and the new flags are listed in it.
- [ ] Works outside a project using the default config.
- [ ] Tests and README/docs updated.
