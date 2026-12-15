---
id: 59571847-f49c-4445-b582-981da00df186
title: Resolve partial versions and --latest in ot upgrade
type: feature
status: completed
size: medium
created_at: 2026-12-15T10:31:02.970493+00:00
updated_at: 2026-12-15T12:39:42.520095+00:00
author:
  name: Tom Hicks
  email: headhunter3@gmail.com
dependencies:
  - c21256ab-e8b2-4565-aac3-73d0b6d77593
tags:
  - feature
---

# Resolve partial versions and --latest in ot upgrade

## Overview

- `ot upgrade --version X` upgrades to the newest **stable** release whose major version is X. `ot upgrade --version X.Y` does the same for major.minor X.Y.
- `ot upgrade --latest` upgrades to the newest stable release.
- A stable release is one without a `-*` suffix such as `-dev` or `-rc.N`. A full version, including a prerelease like `0.5.0-rc.1`, is still used exactly as written. `0.4.1-dev` already fails because there is no such published release.
- All of these work inside a project (updating `.ot/config.json`) and outside one (updating the global default from `c21256`).

## Design notes

- **Decided:** GitHub Releases is the source of truth. Release discovery lists published releases from the GitHub Releases API (`https://api.github.com/repos/<OT_GITHUB_REPO>/releases`, `tag_name`). That needs no change to the release pipeline. An `OT_RELEASES_INDEX_URL` override, pointing at a JSON list of versions, lets tests and mirrors work offline. `--mirror` directories are listed directly.
- When the network is unavailable, fall back to versions already in `~/.ot/versions/`, and say so.
- The resolved version is printed before upgrading, e.g. `Resolved 0.4 -> 0.4.3`.

## Acceptance Criteria

- [x] `--version X` and `--version X.Y` resolve to the newest matching stable release.
- [x] `--latest` resolves to the newest stable release. It is mutually exclusive with `--version`, and one of the two is required.
- [x] Prereleases are never chosen by partial or `--latest` resolution.
- [x] Works inside a project (project config) and outside (global default).
- [x] Clear errors when nothing matches or the release list can't be fetched and nothing is cached.
- [x] Tests (offline index), README, and ADR-0015 updated.

## Comments

### Comment by Tom Hicks <headhunter3@gmail.com> on 2026-12-15T12:39:42.228171+00:00
<!-- comment-id: 637b271e-1a3c-4137-a8f9-785b9038a448 -->

Implemented: list_release_versions / list_mirror_versions (src/ot/cache.py) read the GitHub Releases API (paginated, drafts skipped) or OT_RELEASES_INDEX_URL; resolve_version_spec (src/ot/upgrade.py) picks the newest stable match for X / X.Y / latest, falling back to ~/.ot/versions with a warning when the list is unreachable. The launcher's resolve_requested_version resolves before dispatch, prints 'Resolved X -> X.Y.Z' to stderr and rewrites args to the full version (so the target never needs --latest); cmd_upgrade also resolves when run directly. upgrade --version/--latest are a required mutually exclusive group. Partial versions also work for init and completion. Verified against the live API (latest -> 0.4.0). Tests: TestResolveVersionSpec, TestUpgradePartialVersions. README, ADR-0015 updated.
