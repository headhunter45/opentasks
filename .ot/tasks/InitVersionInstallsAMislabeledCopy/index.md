---
id: 3b09e233-9d60-4f6c-9cd7-148456caf376
title: init --version installs a mislabeled copy of the running binary
type: bug
status: completed
size: small
created_at: 2026-12-15T09:27:11.546859+00:00
updated_at: 2026-12-15T09:29:28.993385+00:00
author:
  name: Tom Hicks
  email: headhunter3@gmail.com
tags:
  - bug
---

# init --version installs a mislabeled copy of the running binary

## Problem Summary

`install_project_binary` copies the *running* zipapp into `.ot/bin/<X>/ot.zipapp` and writes a manifest claiming version `X`, even when the running binary is a different version.

## Steps to Reproduce

1. Install the 0.4.0 zipapp as the global `ot`.
2. Run `ot init --version 0.4.1` in an empty folder.
3. `.ot/bin/0.4.1/ot.zipapp` is the 0.4.0 binary. Nothing ever downloads the real 0.4.1, and `ot upgrade --version 0.4.1` reports "already up to date".

## Expected Behavior

`init --version X` installs the genuine `X` artifact (from the `~/.ot/versions` cache, a mirror, or a GitHub Release download). It fails with a clear error if `X` cannot be obtained. The running zipapp is copied only when its own version is `X`.

## Acceptance Criteria

- [ ] Running zipapp is copied only when its `__version__` equals the requested version.
- [ ] Otherwise the real artifact is fetched via the cache/mirror/download path.
- [ ] Unavailable versions fail `init` with a non-zero exit and clear message.
- [ ] Regression test covering a zipapp running `init --version` for another version.

## Comments

### Comment by Tom Hicks <headhunter3@gmail.com> on 2026-12-15T09:29:28.714211+00:00
<!-- comment-id: 5cf8f1a9-0830-4c7b-afda-6a5e0217e539 -->

Implemented: install_project_binary only copies the running zipapp when its baked version matches; otherwise fetch_version_artifact supplies the real release. init_project resolves the artifact before writing anything. Added read_zipapp_version helper and regression tests.
