# Changes for version v0.4.1

- Support release candidate tags (`vX.Y.Z-rc.N`) in the GitHub Actions release workflow as pre-releases without deploying GitHub Pages (`829b91`).
- `ot init --version X` run from a zipapp of another version now installs the genuine `X` release artifact instead of a copy of itself labelled `X`. It fails cleanly, writing nothing, if `X` is unavailable (`3b09e2`).
- `init --version X` and `upgrade --version X` now always run with Open Tasks X's own zipapp, downloading it first if needed, from `ot`, `oat`, or `oat.bat`, inside or outside a project. A configured `toolVersion` that is invalid or unavailable now fails with a clear error instead of silently running a different version, and `ot upgrade` can repair it (`6c3bcb`).
- `ot upgrade --version X` now writes X's own `oat` / `oat.bat`, and re-running it at the current version repairs missing wrapper scripts and `.ot/bin/<version>/` (`afeaba`).
- `ot upgrade --version X` now also updates the global `ot` launcher (`~/.local/bin/ot`) to X when it is an older Open Tasks zipapp. It never downgrades the launcher, and leaves a non-zipapp `ot` alone. Outside a project it updates only the launcher, and `--no-launcher` skips the update (`54dbcc`).
- Added bash/zsh tab completion via `eval "$(ot completion bash|zsh)"`. It completes subcommands, options, task IDs (with titles in zsh), statuses, types, sizes, config keys, schema targets and paths for `ot` and `./oat`, and uses the project's own version (`2c69de`).
