# ADR-0009 - Project Installed Tool Versions

Status:
Accepted

Context:

Projects may require different OT versions.

A user's globally installed OT version may not match the version expected by all projects.

Decision:

Projects shall install their configured OT implementation under:

.ot/bin

The globally installed OT executable is a wrapper responsible for locating and invoking the expected project version.

Reasoning:

Projects should remain independent of user workstation upgrades.

Alternatives Considered:

### Single Global Installation

Pros:

- Simple deployment

Cons:

- Difficult upgrades
- Project incompatibility

### Python Package Per Project

Pros:

- Strong isolation

Cons:

- High storage overhead
- Additional virtual environments

### Bundled Runtime Per Project

Pros:

- Full isolation

Cons:

- Significant duplication
- Large project footprint

Consequences:

Positive:

- Version consistency
- Repeatable project behavior
- Reduced upgrade risk

Negative:

- Multiple copies of OT may exist
- Upgrade logic required

## Amendments (As-Built)

- **Versioned Subdirectory Layout**: Project-installed binaries are stored in versioned subdirectories under `.ot/bin/<version>/ot.zipapp` alongside `.ot/bin/<version>/ot-manifest.json` (`src/ot/upgrade.py`, `src/ot/installation.py`, `src/ot/launcher.py`), allowing multiple versions to coexist during upgrades or branch switches while retaining backward-compatible fallback lookup for legacy flat `.ot/bin/ot.zipapp` layouts.
- **Configured Version Key**: The project's expected tool version is recorded at `system.toolVersion` in `.ot/config.json`.
- **Automatic Download & User Version Cache**: When the launcher (`run_launcher` / `ensure_project_binary` in `src/ot/launcher.py`) or project wrapper (`oat`) runs in a project whose configured `system.toolVersion` is not yet installed under `.ot/bin/<version>/`, it checks the shared user cache (`~/.ot/versions/<version>/ot.zipapp`, or `$OT_USER_HOME/versions/<version>/ot.zipapp`), downloads the release `.zipapp` and verifies its SHA-256 against `SHA256SUMS` from GitHub Releases if not cached (`src/ot/cache.py`), and populates `.ot/bin/<version>/`.
- **Git Ignore Management**: `ot init` automatically ensures `.ot/bin/` is added to the project's `.gitignore` (`_ensure_gitignore_entry` in `src/ot/installation.py`) so binary artifacts are not committed to source control.

- **Genuine Artifacts on `init --version`**: When `ot init` runs from a packaged zipapp, it copies itself into `.ot/bin/<version>/` only when its own baked version (`read_zipapp_version` in `src/ot/packaging.py`) equals the requested version. Otherwise it installs the real release artifact for that version through the cache, mirror or download path (`fetch_version_artifact`). If that version can't be obtained, `init` fails before writing any project files (task `3b09e2`).
- **Requested and Configured Versions Are Always Honoured** (task `6c3bcb`, from v0.4.1):
  - `init --version X` and `upgrade --version X` always run with X's own zipapp, whether started from the global `ot`, `./oat`, `oat.bat`, or a project binary, and inside or outside a project. If X isn't cached, it is downloaded into `~/.ot/versions/X/` first (`requested_version` / `dispatch_to_version` in `src/ot/launcher.py`). The dispatched process receives `OT_DISPATCHED_VERSION=X` so it doesn't dispatch again.
  - For any other command in a project, the configured `system.toolVersion` is resolved by `resolve_project_binary`, downloading it if needed. If that version is invalid or unavailable, the command exits 1 with a clear error, the same way an unavailable `--version X` does. Older releases quietly fell back to the launcher's own code instead.
  - `ot version` still works in such a project, and `ot upgrade --version X` repairs an invalid `toolVersion`.
- **Global Launcher Upgrades** (task `54dbcc`): `ot upgrade --version X` also replaces the user's global launcher with X (`update_global_launcher` in `src/ot/upgrade.py`). The launcher is found through `$OT_LAUNCHER_PATH` (which the launcher sets when it hands off a command), then `ot` on `PATH`, then `~/.local/bin/ot`. The file is replaced atomically, and only if it is an Open Tasks zipapp older than X: it is never downgraded, and a non-zipapp `ot` such as a pip entry point is left alone. Outside a project, `ot upgrade` updates only the launcher. `--no-launcher` (or `OT_NO_LAUNCHER_UPDATE=1`) skips the step. When running from a source checkout, the launcher is updated only if `OT_LAUNCHER_PATH` names it.
- **Highest Local Version Outside a Project** (task `4c6380`, from v0.4.1):
  - Outside a project, and for `init` or `completion` without `--version`, the launcher runs the highest Open Tasks version available locally. It picks the higher of its own version and every `~/.ot/versions/<v>/ot.zipapp` (`cached_versions` / `highest_local_version` / `default_local_binary` in `src/ot/launcher.py`). Prereleases rank by normal semver precedence. This never downloads anything. A source checkout always runs its own code.
  - `completion` accepts `--version X` like `init` and `upgrade`, and dispatches to X, downloading it if needed. Versions before 0.4.1 have no `completion` command and are rejected with a clear error.
  - `ot version` outside a project prints the default version it would run.
  - Inside a project, the configured `system.toolVersion` still decides.
- **Global Default Version** (task `fd30b0`, from v0.4.1): outside a project the launcher resolves the version in this order: explicit `--version X`, then `system.toolVersion` in `~/.ot/config.json` (downloaded if needed), then the highest local version, then its own code (`global_default_version` / `default_binary` in `src/ot/launcher.py`). An invalid or unavailable default, or one too old for the command (such as `completion` before 0.4.1), prints a warning and falls back; it never fails the command. Tab completion uses the default only if it is already cached, and stays silent. `ot version` outside a project shows the configured default.
