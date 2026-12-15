# Open Tasks (ot)

Open Tasks is a repository-native, database-free task and planning management tool designed for modern development workflows.

---

## Key Features

- **Repository-Native Storage**: All tasks, bugs, epics, and meeting notes are stored as Markdown documents with YAML frontmatter in `.ot/tasks/`.
- **Database-Free**: Everything is persisted directly in Git or your local filesystem.
- **UUID & Git-Style Short Identifiers**: Stable UUID-backed internal references with convenient, unambiguous short prefix identifiers for human interaction.
- **Direct File Editing**: Seamless round-trip editing via text editors or the CLI without loss of custom user sections.
- **Dependency & Hierarchy Graphs**: Unified WorkItem model supporting arbitrary parent/child nesting and bidirectional blocker/dependency tracking.
- **First-Class Validation & Repair**: `ot check` and `ot check --fix` for automatic detection and repair of configuration and filesystem inconsistencies.

---

## Quick Start

### Installation

Install the standalone executable launcher:

```bash
curl -fsSL https://headhunter45.github.io/opentasks/install.sh | bash
```

Or download the latest standalone binary directly from [GitHub Releases](https://github.com/headhunter45/opentasks/releases/latest).

### Shell Completion

Add one line to your shell startup file to tab-complete commands, options, task IDs, statuses, types, sizes and config keys for both `ot` and `./oat`:

```bash
eval "$(ot completion bash)"   # ~/.bashrc
eval "$(ot completion zsh)"    # ~/.zshrc
```

Completion always runs the project's own version, so the setup line never needs updating after an upgrade.

Add `--version X` (for example `ot completion zsh --version 0.4.1`) to emit the script from a specific release, downloading it if needed.

### Upgrading

```bash
ot upgrade --version 0.4.2                 # upgrade this project, its oat / oat.bat, and the global ot launcher
ot upgrade --version 0.4.2 --no-launcher   # leave the global launcher alone
ot upgrade --version 0.4                   # newest stable 0.4.x release (also: --version 0 for 0.x.y)
ot upgrade --latest                        # newest stable release (never a -rc / -dev prerelease)
ot upgrade --version 0.4.2                 # outside a project: set the default version and update the launcher
```

From v0.4.1, the target release runs every upgrade itself, so the project gets that release's binary and wrapper scripts. The global launcher (`~/.local/bin/ot`) is updated only if it is an older Open Tasks zipapp, so it is never downgraded. `ot init --version X` likewise runs release X, downloading it first if needed.

Outside a project, and for `ot init` or `ot completion` without `--version`, `ot` runs your default version if you have set one:

```bash
ot config set system.toolVersion 0.4.1 --global   # written to ~/.ot/config.json
```

It is downloaded if needed. If it is unset, invalid or unavailable, `ot` warns and runs the highest version available locally instead. That is the higher of the launcher itself and any release already downloaded into `~/.ot/versions/`, and it never triggers a download. Inside a project, the project's own `system.toolVersion` always decides. `ot version` shows which default applies.

Outside a project, `ot upgrade --version X` downloads X and makes it your default version (`system.toolVersion` in `~/.ot/config.json`). Moving the default to an older version needs `--force`.

If you are on v0.4.0 or earlier, update the launcher once by hand. For example, copy a downloaded release over it with `cp ~/.ot/versions/0.4.1/ot.zipapp ~/.local/bin/ot`.

### Repository Workflow

Open Tasks self-hosts its own task tracking directly within this repository using the `./oat` project wrapper:

```bash
# Verify project version & integrity
./oat version
./oat check

# Query the active backlog (supports multi-column, comma-separated, prefix, and positional ID filtering)
./oat task list -s triage,planned,in_progress

# Sort and filter any list (--sort fields, '-field' for descending, --reverse, --has-/--no-comments, --has-/--no-dependencies)
./oat task list -s planned --sort size,-created --no-dependencies

# List the configured types, statuses, and sizes (with labels and descriptions)
./oat task --help --types --statuses --sizes

# Search titles, descriptions, and comments (restrict with --title / --description / --comments)
./oat task find "tab completion" -s planned

# Create a new feature task
./oat task create "My New Feature" --type feature --size medium

# Update a task's status or frontmatter fields
./oat task update "My New Feature" --status in_progress --tag core
```

### Running Unit Tests & Coverage
 
```bash
# Standard library test runner
PYTHONPATH=src python3 -m unittest discover -s tests

# Run tests with HTML and LCOV coverage reports
pip install -r requirements-dev.txt
./scripts/test-coverage
```

---

## Documentation & Architecture

* **Web Portal & Guides**: [https://headhunter45.github.io/opentasks/](https://headhunter45.github.io/opentasks/)
* **Architecture Decision Records (ADRs)**: [docs/design/adrs/](docs/design/adrs/)
* **Design Specifications**: [docs/design/](docs/design/)
