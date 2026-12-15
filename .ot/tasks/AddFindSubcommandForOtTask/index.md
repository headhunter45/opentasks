---
id: e78e2baf-446c-4a19-84dc-776f849b82d8
title: Add ot task find to search titles, descriptions, and comments
type: feature
status: completed
size: medium
created_at: 2026-12-15T06:58:24.095500+00:00
updated_at: 2026-12-15T15:54:41.584848+00:00
author:
  name: Tom Hicks
  email: headhunter3@gmail.com
---

# Add ot task find to search titles, descriptions, and comments

## Overview

Original request: "Add find subcommand for ot task that searches titles for the text provided and allows limiting to just title, description, and comments or any combination with all being the default search."

`ot task find <text>` searches WorkItems for the text and prints matches in the same table format as `ot task list`.

## Acceptance Criteria

- [x] `ot task find <text>` searches title, description (body), and comments by default; case-insensitive substring match.
- [x] `--title`, `--description`, `--comments` flags restrict the search to any combination of those fields.
- [x] Output matches `ot task list` columns; exit 0 with a "no matches" note when nothing matches.
- [x] Works with existing `ot task list` filters where reasonable (e.g. `--status`, `--type`).
- [x] Tests and README/docs updated.

## Comments

### Comment by Tom Hicks <headhunter3@gmail.com> on 2026-12-15T15:54:41.259326+00:00
<!-- comment-id: 7ffad723-897b-429b-9ba8-5cb644c0946c -->

Implemented cmd_task_find / find_matches in src/ot/cli.py. Case-insensitive substring search of title, description (body minus its '# Title' heading) and comments; --title/--description/--comments restrict to any combination (default all). Reuses the task list filters (--id, --status, --type, --size, --tag, --author, --width) via new shared helpers _validate_list_filters / _filter_items / _print_task_table, which cmd_task_list now uses too. --json adds matched_in. No matches prints a note and exits 0. Tests: TestTaskFind in tests/test_cli.py. README and docs/design/06-cli-reference.md updated.
