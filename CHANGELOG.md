# Changes for version v0.4.1

- Support release candidate tags (`vX.Y.Z-rc.N`) in the GitHub Actions release workflow as pre-releases without deploying GitHub Pages (`829b91`).
- `ot init --version X` run from a zipapp of another version now installs the genuine `X` release artifact instead of a copy of itself labelled `X`. It fails cleanly, writing nothing, if `X` is unavailable (`3b09e2`).
