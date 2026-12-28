# Templar CLI for Homebrew

Install the [Templar CLI](https://docs.tplr.ai/introduction/installation) on Apple Silicon or Intel macOS, or on 64-bit ARM or x86 Linux.

```sh
brew install templar-labs/tap/tplr
tplr --version
```

If you previously used the shell installer, run `type -a tplr` to check which copy your shell uses. The Homebrew binary is at `$(brew --prefix)/bin/tplr`.

To update a Homebrew installation, use `brew update` followed by `brew upgrade templar-labs/tap/tplr`. To remove it, use `brew uninstall templar-labs/tap/tplr`.

## Maintaining the formula

Choose a stable [CLI release](https://github.com/templar-labs/basilica/releases) tagged `basilica-cli-vX.Y.Z`. This repository also ships SDK releases. Check the tag and prerelease flag before updating. Download the four native `tplr-` archives, compare their SHA-256 hashes against both GitHub's release metadata and the corresponding `.sha256` assets, and update the version and all four digests in the same commit.

Test a clean install from the tap on each supported platform, then run `brew test templar-labs/tap/tplr`. The test uses local CLI commands and needs no Templar credentials.
