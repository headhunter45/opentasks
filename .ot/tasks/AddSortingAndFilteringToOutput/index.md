---
id: ffa27159-9fcf-4af7-8650-536a9bdc065b
title: Add generic sorting and filtering to list output
type: feature
status: completed
size: large
created_at: 2026-12-15T06:49:08.954704+00:00
updated_at: 2026-12-15T15:59:49.261409+00:00
author:
  name: Tom Hicks
  email: headhunter3@gmail.com
---

# Add generic sorting and filtering to list output

## Overview

Add sorting and filtering, preferably in a generic way that works outside of `ot task list` as well (e.g. `ot meeting list`, `ot attachment list`, `ot task find`).

- Sort by: title, status, id, type, created_date, comment_count, dependency_count.
- Filter by: title, status, type, has_comments, has_dependencies.

## Acceptance Criteria

- [x] Shared sort/filter layer usable by every list-style command.
- [x] `--sort <field>[,<field>...]` with ascending/descending (e.g. `-created_date` or `--reverse`).
- [x] Filters for title (substring), status, type, `--has-comments`, `--has-dependencies` (and their negations).
- [x] Consistent with existing `ot task list` filter syntax (comma-separated values, positional IDs).
- [x] Applied to `ot task list` plus at least one other list command.
- [x] Tests and README/docs updated.

## Comments

### Comment by Tom Hicks <headhunter3@gmail.com> on 2026-12-15T15:59:48.968276+00:00
<!-- comment-id: 4e1bfda8-60a5-4b84-aa62-98076e4b283a -->

Implemented the shared layer in src/ot/listing.py (SortField, parse_sort/sort_items with stable multi-field sorts and None-last, ordered_key for configured status/type/size order, add_sort_arguments, add_presence_filter/filter_presence, matches_any, join_sort_values so '--sort -field' parses). Applied to task list, task find, meeting list (now comma/repeatable --status/--type) and attachment list. Task presence filters: --has-/--no-comments, --has-/--no-dependencies. Title filter changed from prefix to substring (WorkItemIndex.filter). Tab completion offers sort field names per command. Tests: tests/test_listing.py, plus TestCompleter.test_sort_fields. README and docs/design/06-cli-reference.md updated.
