# Changes for version v0.4.1

- Support release candidate tags (`vX.Y.Z-rc.N`) in the GitHub Actions release workflow as pre-releases without deploying GitHub Pages (`829b91`).
- `ot init --version X` run from a zipapp of another version now installs the genuine `X` release artifact instead of a copy of itself labelled `X`. It fails cleanly, writing nothing, if `X` is unavailable (`3b09e2`).
- `init --version X` and `upgrade --version X` now always run with Open Tasks X's own zipapp, downloading it first if needed, from `ot`, `oat`, or `oat.bat`, inside or outside a project. A configured `toolVersion` that is invalid or unavailable now fails with a clear error instead of silently running a different version, and `ot upgrade` can repair it (`6c3bcb`).
- `ot upgrade --version X` now writes X's own `oat` / `oat.bat`, and re-running it at the current version repairs missing wrapper scripts and `.ot/bin/<version>/` (`afeaba`).
