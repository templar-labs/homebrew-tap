#!/usr/bin/env python3
"""Reconcile the official tap or verify it remotely from a release pipeline."""

import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from urllib.request import urlopen

SOURCE = "templar-labs/basilica"
TAP = "templar-labs/homebrew-tap"
FORMULA = Path("Formula/tplr.rb")
NUMBER = r"(?:0|[1-9][0-9]*)"
VERSION = rf"{NUMBER}\.{NUMBER}\.{NUMBER}"
TAG = "basilica-cli-v"
BASE = f"https://github.com/{SOURCE}/releases/download/{TAG}"
TARGETS = (
    "aarch64-apple-darwin",
    "x86_64-apple-darwin",
    "aarch64-unknown-linux-musl",
    "x86_64-unknown-linux-musl",
)


def api(path, accept="application/vnd.github+json"):
    # Never forward credentials to redirects or release download hosts.
    headers = {"Accept": accept, "User-Agent": "templar-tap"}
    if token := os.getenv("TAP_READ_TOKEN"):
        headers["Authorization"] = "Bearer " + token
    while True:
        connection = http.client.HTTPSConnection("api.github.com", timeout=30)
        try:
            connection.request("GET", "/repos/" + path, headers=headers)
            response = connection.getresponse()
            # Repository-scoped Actions tokens may lack cross-repository access.
            if response.status in (401, 403, 404) and headers.pop("Authorization", None):
                continue
            if response.status != 200:
                raise OSError(f"GitHub returned {response.status} for {path}")
            more = 'rel="next"' in response.getheader("Link", "")
            return response.read().decode("utf-8"), more
        finally:
            connection.close()


def version(text):
    if not re.fullmatch(VERSION, text):
        raise ValueError(f"expected stable X.Y.Z version, got {text!r}")
    return tuple(map(int, text.split(".")))


def latest():
    # The repository also publishes SDK releases and CLI previews.
    candidates = {}
    page = 1
    while True:
        body, more = api(f"{SOURCE}/releases?per_page=100&page={page}")
        releases = json.loads(body)
        if not isinstance(releases, list):
            raise ValueError("invalid releases response")
        for release in releases:
            tag = release["tag_name"]
            if (release["draft"] is False and release["prerelease"] is False
                    and re.fullmatch(TAG + VERSION, tag)):
                candidates[version(tag[len(TAG):])] = release
        if not more:
            break
        page += 1
    if not candidates:
        raise ValueError("no stable CLI release")
    return candidates[max(candidates)]


def assets(release):
    tag = release["tag_name"]
    number = tag[len(TAG):]
    selected = {}
    for target in TARGETS:
        name = f"tplr-{number}-{target}.tar.gz"
        for filename in (name, name + ".sha256"):
            matches = [a for a in release["assets"] if a["name"] == filename]
            if len(matches) != 1:
                raise ValueError(f"expected exactly one {filename}")
            asset = matches[0]
            url = BASE + number + "/" + filename
            digest = asset.get("digest") or ""
            if (asset.get("state") != "uploaded" or asset.get("browser_download_url") != url
                    or not re.fullmatch("sha256:[0-9a-f]{64}", digest)):
                raise ValueError(f"invalid release metadata for {filename}")
            selected[filename] = (url, digest[7:])
    return selected


def verify_downloads(selected):
    for name, (url, expected) in selected.items():
        digest = hashlib.sha256()
        with urlopen(url, timeout=60) as response:
            if name.endswith(".sha256"):
                body = response.read(4097)
                archive = name.removesuffix(".sha256")
                if len(body) > 4096 or body.decode("ascii").split() != [selected[archive][1], archive]:
                    raise ValueError(f"invalid checksum sidecar {name}")
                digest.update(body)
            else:
                for chunk in iter(lambda: response.read(1024 * 1024), b""):
                    digest.update(chunk)
        if digest.hexdigest() != expected:
            raise ValueError(f"download digest mismatch for {name}")


def render(formula, number, selected):
    # Keep the reviewed Ruby install and test code. Bind each hash to its URL.
    declaration = re.compile(rf'^  release = "({VERSION})"$', re.M)
    releases = declaration.findall(formula)
    if len(releases) != 1 or formula.count("sha256 ") != len(TARGETS):
        raise ValueError("unexpected formula structure")
    current = releases[0]
    if version(number) < version(current):
        raise ValueError(f"refusing downgrade from {current} to {number}")
    updated = declaration.sub(f'  release = "{number}"', formula)
    for target in TARGETS:
        url = BASE + "#{release}/tplr-#{release}-" + target + ".tar.gz"
        pattern = re.escape(f'url "{url}"\n      sha256 ') + '"[0-9a-f]{64}"'
        digest = selected[f"tplr-{number}-{target}.tar.gz"][1]
        updated, count = re.subn(pattern, f'url "{url}"\n      sha256 "{digest}"', updated)
        if count != 1:
            raise ValueError(f"missing or duplicate URL for {target}")
    if current == number and updated != formula:
        raise ValueError(f"refusing to repin changed assets for {number}")
    return updated


def reconcile(check, minimum=None):
    release = latest()
    number = release["tag_name"][len(TAG):]
    if minimum and version(number) < version(minimum):
        raise ValueError(f"stable CLI {number} is older than requested {minimum}")
    selected = assets(release)
    if check:
        before, _ = api(f"{TAP}/contents/{FORMULA.as_posix()}?ref=main",
                        "application/vnd.github.raw+json")
    else:
        before = FORMULA.read_text(encoding="utf-8")
    after = render(before, number, selected)
    if check and after != before:
        raise ValueError(f"tap has not yet published CLI {number}")
    if check or after != before:
        verify_downloads(selected)
    if after != before:
        with tempfile.TemporaryDirectory(dir=FORMULA.parent) as directory:
            tmp = Path(directory) / FORMULA.name
            tmp.write_text(after, encoding="utf-8")
            tmp.chmod(0o644)
            os.replace(tmp, FORMULA)
        print(f"Prepared tplr {number}")
    else:
        print(f"Tap matches stable tplr {number}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="verify the remote tap without writing")
    mode.add_argument("--update", action="store_true", help="update the local formula atomically")
    parser.add_argument("--require-cli", metavar="X.Y.Z", help="minimum stable version for --check")
    parser.add_argument("--wait-seconds", type=int, default=0, help="retry remote checks until timeout")
    args = parser.parse_args()
    if args.require_cli is not None and not re.fullmatch(VERSION, args.require_cli):
        parser.error("--require-cli needs a stable X.Y.Z version")
    if args.wait_seconds < 0 or (args.update and (args.wait_seconds or args.require_cli)):
        parser.error("only --check accepts a minimum version or a nonnegative wait")
    deadline = time.monotonic() + args.wait_seconds
    while True:
        try:
            reconcile(args.check, args.require_cli)
            return 0
        except (OSError, ValueError, KeyError, http.client.HTTPException) as exc:
            print(f"Tap check failed: {exc}", file=sys.stderr, flush=True)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return 1
            time.sleep(min(120, remaining))


if __name__ == "__main__":
    sys.exit(main())
