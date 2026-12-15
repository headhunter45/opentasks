---
id: 2c69dea7-ae43-47a8-8dfe-84e5660f3440
title: Add bash/zsh tab completion for ot
type: feature
status: planned
size: medium
created_at: 2026-12-15T08:37:58.832510+00:00
updated_at: 2026-12-15T10:04:53.036039+00:00
author:
  name: Tom Hicks
  email: headhunter3@gmail.com
---

# Add bash/zsh tab completion for ot

## Overview

Original request: "Add tab completion for bash/zsh to ot. This should complete commands, ids, statuses, types, etc."

It should work about as well as git's tab completion. Version detection would be nice, but completion that only knows the version that emitted the setup script is acceptable. If git's approach is too complicated, use an fzf-style setup where `.bashrc` / `.zshrc` evaluates the script for the current shell:

```shell
eval "$(ot completion bash)"
eval "$(ot completion zsh)"
```

Proposed approach: `ot completion bash|zsh` prints a small shell script that delegates every completion request to a hidden `ot __complete` command. Because `ot` dispatches to the project's configured version, completions always match the version actually in use, with no need to regenerate the script after upgrades.

## Acceptance Criteria

- [ ] `ot completion bash` and `ot completion zsh` print setup scripts suitable for `eval`.
- [ ] Completes subcommands and nested commands (e.g. `ot task st<TAB>`), and options for the current command.
- [ ] Completes WorkItem short IDs (with titles as descriptions in zsh) where an ID is expected.
- [ ] Completes values for `--status`, `--type`, `--size` from the resolved project config, and other enumerable values (e.g. `config get` keys, `schema` targets, `init` directory as files).
- [ ] Also works for `./oat`.
- [ ] Fast enough for interactive use, and fails silently (no completions, no errors) outside a project or on errors.
- [ ] Tests and README/docs updated.
