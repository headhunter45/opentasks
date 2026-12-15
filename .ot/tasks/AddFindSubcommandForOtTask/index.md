---
id: e78e2baf-446c-4a19-84dc-776f849b82d8
title: Add ot task find to search titles, descriptions, and comments
type: feature
status: planned
size: medium
created_at: 2026-12-15T06:58:24.095500+00:00
updated_at: 2026-12-15T10:04:52.416066+00:00
author:
  name: Tom Hicks
  email: headhunter3@gmail.com
---

# Add ot task find to search titles, descriptions, and comments

## Overview

Original request: "Add find subcommand for ot task that searches titles for the text provided and allows limiting to just title, description, and comments or any combination with all being the default search."

`ot task find <text>` searches WorkItems for the text and prints matches in the same table format as `ot task list`.

## Acceptance Criteria

- [ ] `ot task find <text>` searches title, description (body), and comments by default; case-insensitive substring match.
- [ ] `--title`, `--description`, `--comments` flags restrict the search to any combination of those fields.
- [ ] Output matches `ot task list` columns; exit 0 with a "no matches" note when nothing matches.
- [ ] Works with existing `ot task list` filters where reasonable (e.g. `--status`, `--type`).
- [ ] Tests and README/docs updated.
