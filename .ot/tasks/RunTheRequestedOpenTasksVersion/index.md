---
id: 6c3bcb85-e33f-48a0-ab8c-2273b8f55969
title: Run the requested Open Tasks version for --version and the configured toolVersion
type: feature
status: completed
size: medium
created_at: 2026-12-15T09:27:11.706455+00:00
updated_at: 2026-12-15T09:32:00.544613+00:00
author:
  name: Tom Hicks
  email: headhunter3@gmail.com
tags:
  - feature
---

# Run the requested Open Tasks version for --version and the configured toolVersion

## Overview

`ot`, `oat`, and `oat.bat` must respect `init --version X` and `upgrade --version X`, inside or outside a project. They do this by running `X`'s own zipapp, downloading it to `~/.ot/versions/X/` first if needed.

A configured `system.toolVersion` that is not installed, is invalid, or cannot be obtained must behave the same way. The tool tries to download and run it, and if that is impossible it fails with a clear error. It must not silently run a different version.

## Acceptance Criteria

- [ ] Launcher dispatches `init`/`upgrade` with `--version X` to X's zipapp (cache, mirror, download) unless already running X.
- [ ] Works when invoked via global `ot`, `./oat`, `oat.bat`, and when already delegated into a project binary.
- [ ] Unavailable or invalid requested version fails with a non-zero exit and clear message.
- [ ] Configured toolVersion that is missing is downloaded and run. If it is invalid or unavailable, the command fails with the same kind of error, instead of falling back to the launcher's own code.
- [ ] `version`, `init`, and `upgrade` still work in a project whose configured version is broken, so it can be repaired.
- [ ] `oat` / `oat.bat` wrappers fail clearly instead of silently falling back to another version.
- [ ] Tests cover dispatch and failure cases.

## Comments

### Comment by Tom Hicks <headhunter3@gmail.com> on 2026-12-15T09:32:00.257473+00:00
<!-- comment-id: ae5898ab-4e3f-4be6-a2f1-83dd1f737ce8 -->

Implemented launcher dispatch (requested_version/dispatch_to_version), strict resolve_project_binary with LauncherError, wrappers that fail clearly, and upgrade tolerance for an invalid current toolVersion. Tests in tests/test_version_dispatch.py.
