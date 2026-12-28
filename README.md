# Templar CLI for Homebrew

Install the [Templar CLI](https://docs.tplr.ai/introduction/installation) on Apple Silicon or Intel macOS, or on ARM64 or x86_64 Linux.

```sh
brew install templar-labs/tap/tplr
tplr --version
```

If you previously used the shell installer, run `type -a tplr` to check which copy your shell uses. The Homebrew binary is at `$(brew --prefix)/bin/tplr`.

To update a Homebrew installation, use `brew update` followed by `brew upgrade templar-labs/tap/tplr`. To remove it, use `brew uninstall templar-labs/tap/tplr`.

## Updating the formula

[Reconcile stable Templar CLI](.github/workflows/reconcile.yml) checks [public releases](https://github.com/templar-labs/basilica/releases) on a five-minute schedule and on a `reconcile` repository dispatch. GitHub can delay scheduled jobs. Running the workflow manually always tests all four platforms and never publishes. Dispatch payloads cannot select a release or modify the formula.

The updater chooses the highest published stable `basilica-cli-vX.Y.Z` across all release pages. It ignores SDK tags, drafts and prereleases. It rejects downgrades and changes to a published version's hashes. New CLI versions require four native archives and four checksum files. Each download must match its GitHub SHA-256 digest, and each checksum file must identify its archive and hash.

Jobs run Homebrew style, audit, install and test on macOS and Linux for ARM64 and x86_64. Only the final job gets write permission in this repository. It rebuilds the tested formula, verifies its digest and commits only `Formula/tplr.rb` if `main` still points at the original commit. A competing change or superseding release causes the job to stop. The next scheduled run starts fresh. No access to the source repository is required beyond public reads.

## Release checks

Use Python 3.10 or later. From any checkout, a pinned copy of [the verifier](scripts/reconcile.py) can check the published tap. A CLI promotion supplies the minimum stable version. SDK publication omits the version so an SDK tag can never become a CLI version.

```sh
python3 scripts/reconcile.py --check --require-cli 0.38.0 --wait-seconds 1800
python3 scripts/reconcile.py --check --wait-seconds 1800
```

The check fails if the tap is still behind when retries expire. It downloads and verifies all eight files after the formula matches. The optional `TAP_READ_TOKEN` authenticates public API reads only. CI can use its own read-only GitHub token. Archive downloads are anonymous.

If the tap lags, inspect [workflow runs](https://github.com/templar-labs/homebrew-tap/actions/workflows/reconcile.yml) and confirm scheduled Actions are enabled. Fix the source release or publish a newer stable CLI if any assets are inconsistent. Never repin an existing digest to work around a failure. Maintainers can request another update with `gh api repos/templar-labs/homebrew-tap/dispatches -f event_type=reconcile`.

To test locally, run these commands from this repository. The update command only edits the local formula when a newer verified release exists.

```sh
python3 -B -m unittest discover -s scripts
python3 scripts/reconcile.py --update
git diff -- Formula/tplr.rb
```
