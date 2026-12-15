# ADR-0015 - Transactional Upgrades

Status:
Accepted

Context:

OT upgrades may involve:

- Tool version changes
- Configuration migrations
- Template updates
- Filesystem layout changes

Failed upgrades must not leave projects in an inconsistent state.

Decision:

OT upgrades shall be transactional.

Upgrade activities shall occur in a temporary location until validation succeeds.

The existing installation remains unchanged until completion of the upgrade.

Reasoning:

Partially applied upgrades create difficult recovery scenarios and can corrupt project state.

Alternatives Considered:

### In-Place Upgrades

Pros:

- Simpler implementation

Cons:

- Risk of partial upgrades
- Difficult rollback

### Automatic Rollback

Pros:

- Better recovery

Cons:

- Additional complexity
- More failure modes

Consequences:

Positive:

- Safe upgrades
- Deterministic behavior
- Easier recovery

Negative:

- Increased implementation complexity
- Additional temporary storage requirements

## Amendments (As-Built)

- **Implemented Staging & Commit Flow (`perform_transactional_upgrade` in `src/ot/upgrade.py`)**:
  1. Validates that the target version is a valid semantic version and is greater than the current project version (downgrades raise `UpgradeError`; same-version returns `already_up_to_date`).
  2. Resolves and verifies the target `.zipapp` artifact via local cache (`~/.ot/versions/<version>/`), optional `--mirror` / `OT_MIRROR_DIR`, GitHub Releases (`SHA256SUMS`), or local source build fallback.
  3. Supports `--dry-run` to verify artifact availability without modifying the project.
  4. Copies `.ot/` into a `tempfile.TemporaryDirectory()` staging workspace, runs sequential configuration schema migrations (`run_config_migrations`) on staged `config.json` and `config.local.json`, updates `system.toolVersion` in the staged `config.json`, installs `.ot/bin/<target_version>/ot.zipapp` + `ot-manifest.json`, performs checksum-aware non-destructive template upgrades (`upgrade_project_templates` in `src/ot/templates.py`, task `e04754`), and runs `Validator(staging).validate_all()`.
  5. Only if zero `Severity.ERROR` diagnostics occur in staging are changes committed to the real `.ot/` directory, preserving any older `.ot/bin/<old_version>/` directories, refreshing `oat` / `oat.bat`, and removing legacy `otw` / `otw.bat` scripts.
- **Executed by the Target Version; Same-Version Repair** (tasks `6c3bcb`, `afeaba`): The launcher hands `ot upgrade --version X` to X's zipapp, so X's own migrations, templates and wrapper scripts are applied. An upgrade to the version already configured is no longer a no-op: it reinstalls a missing `.ot/bin/X/` and refreshes `oat` / `oat.bat`. An invalid configured `toolVersion` is treated as `0.0.0`, so the upgrade can repair it.
- **Global Default Version Outside a Project** (task `c21256`, from v0.4.1): outside a project, `ot upgrade --version X` downloads X into `~/.ot/versions/`, sets `system.toolVersion = X` in `~/.ot/config.json` (the default from task `fd30b0`), and then updates the global launcher as before (`_set_global_default_version` in `src/ot/cli.py`). Moving the default to an older version is refused unless `--force` is passed. An unavailable X changes nothing, `--dry-run` only reports the planned change, and `--no-launcher` still sets the default. Inside a project only `.ot/config.json` changes.
- **Partial Versions and `--latest`** (task `595718`, from v0.4.1): `ot upgrade --version X` and `--version X.Y` resolve to the newest stable release in that series, and `ot upgrade --latest` (mutually exclusive with `--version`, one of them required) resolves to the newest stable release. A stable release has no `-*` suffix; prereleases are never chosen, but a full version such as `0.5.0-rc.1` is still used exactly. GitHub Releases is the source of truth: the published list comes from the GitHub Releases API (`list_release_versions` in `src/ot/cache.py`), or from `OT_RELEASES_INDEX_URL` (a JSON list of versions or release objects) for tests and offline mirrors, plus any `--mirror` directory. If the list can't be fetched, versions already in `~/.ot/versions/` are used with a warning; if none are cached, the command fails clearly. The launcher resolves the spec before dispatching (`resolve_requested_version` in `src/ot/launcher.py`, `resolve_version_spec` in `src/ot/upgrade.py`), prints `Resolved 0.4 -> 0.4.3` to stderr, and rewrites the arguments to the full version, so the target release never needs to understand `--latest`. This works inside a project (project config) and outside one (global default), and partial versions are also accepted by `init --version` and `completion --version`.
