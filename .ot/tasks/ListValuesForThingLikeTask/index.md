---
id: d4bf6309-2072-4add-919d-1fa37bcb3714
title: List allowed values for task types, statuses, and sizes
type: feature
status: completed
size: small
created_at: 2026-12-15T06:52:50.685153+00:00
updated_at: 2026-12-15T14:11:08.032513+00:00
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

- [x] `--statuses`, `--types`, `--sizes` (combinable) print key, label, and description for each configured value.
- [x] Values come from the resolved project config, so custom types/statuses/sizes appear.
- [x] Plain `ot task --help` is unchanged, and the new flags are listed in it.
- [x] Works outside a project using the default config.
- [x] Tests and README/docs updated.

## Comments

### Comment by Tom Hicks <headhunter3@gmail.com> on 2026-12-15T14:11:07.742216+00:00
<!-- comment-id: a3a456f6-1e88-4986-b7a6-53ba4139b876 -->

Implemented in src/ot/cli.py: TASK_VALUE_FLAGS, _task_value_request (checked before argparse so --help doesn't exit first) and cmd_task_values. Prints key, label and description from the resolved config (project overrides included; defaults outside a project), sections in the order given. The flags are in an 'allowed values' group in ot task --help; subcommands like 'task list' are never intercepted. Tests: TestTaskAllowedValues in tests/test_cli.py. README and docs/design/06-cli-reference.md updated (also brought the ot upgrade section up to date with --latest / partial versions / outside-project behaviour).
