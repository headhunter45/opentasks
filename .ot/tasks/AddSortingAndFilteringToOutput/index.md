---
id: ffa27159-9fcf-4af7-8650-536a9bdc065b
title: Add generic sorting and filtering to list output
type: feature
status: planned
size: large
created_at: 2026-12-15T06:49:08.954704+00:00
updated_at: 2026-12-15T10:04:52.726060+00:00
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

- [ ] Shared sort/filter layer usable by every list-style command.
- [ ] `--sort <field>[,<field>...]` with ascending/descending (e.g. `-created_date` or `--reverse`).
- [ ] Filters for title (substring), status, type, `--has-comments`, `--has-dependencies` (and their negations).
- [ ] Consistent with existing `ot task list` filter syntax (comma-separated values, positional IDs).
- [ ] Applied to `ot task list` plus at least one other list command.
- [ ] Tests and README/docs updated.
