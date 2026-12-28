import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import reconcile as tap


def release(version):
    tag = tap.TAG + version
    metadata = {"tag_name": tag, "draft": False, "prerelease": False, "assets": []}
    downloads = {}
    for target in tap.TARGETS:
        name = f"tplr-{version}-{target}.tar.gz"
        body = name.encode()
        sha = hashlib.sha256(body).hexdigest()
        checksum = f"{sha}  {name}\n".encode()
        for filename, data in [(name, body), (name + ".sha256", checksum)]:
            url = tap.BASE + version + "/" + filename
            downloads[url] = data
            metadata["assets"].append({
                "name": filename, "state": "uploaded", "browser_download_url": url,
                "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
            })
    return metadata, downloads


class ReconcileTests(unittest.TestCase):
    def setUp(self):
        self.formula = tap.FORMULA.read_text()
        self.release, self.downloads = release("9999.0.0")

    def test_select_across_pages_numerically_ignoring_non_stable_releases(self):
        sdk = {"tag_name": "basilica-sdk-python-v99999.0.0", "draft": False, "prerelease": False}
        small, _ = release("999.99.99")
        higher, _ = release("99999.0.0")
        suffix, _ = release("99999.0.1-rc.1")
        first = [sdk] + [small, dict(higher, prerelease=True), dict(higher, draft=True), suffix]
        with patch.object(tap, "api", side_effect=[
            (json.dumps(first), True), (json.dumps([self.release]), False)
        ]):
            self.assertEqual(tap.latest(), self.release)
        with patch.object(tap, "api", return_value=(json.dumps([sdk, suffix]), False)):
            with self.assertRaises(ValueError):
                tap.latest()

    def test_paginated_api_restricts_credentials_and_retries_public_reads_once(self):
        seen = []

        def capture(method, path, headers):
            seen.append(headers.copy())

        with (patch.dict(tap.os.environ, {"TAP_READ_TOKEN": "test"}),
              patch.object(tap.http.client, "HTTPSConnection") as connect):
            client = connect.return_value
            client.request.side_effect = capture
            response = client.getresponse.return_value
            response.status = 403
            with self.assertRaises(OSError):
                tap.api("test")
            self.assertEqual(len(seen), 2)
            self.assertIn("Authorization", seen[0])
            self.assertNotIn("Authorization", seen[1])
            response.status = 200
            response.read.return_value = b"[]"
            response.getheader.return_value = '<https://example.org>; rel="next"'
            self.assertEqual(tap.api("test"), ("[]", True))
            connect.assert_called_with("api.github.com", timeout=30)

    def test_reject_incomplete_or_substituted_assets(self):
        for change in [
            {"state": "new"}, {"digest": None}, {"digest": "sha256:bad"},
            {"browser_download_url": "https://example.com/tplr"},
        ]:
            with self.subTest(change=change), patch.dict(self.release["assets"][0], change):
                with self.assertRaises(ValueError):
                    tap.assets(self.release)
        for assets in (self.release["assets"][:-1], self.release["assets"] * 2):
            with self.assertRaises(ValueError):
                tap.assets(dict(self.release, assets=assets))

    def test_all_hashes_bound_to_their_archive_and_no_repin_or_downgrade(self):
        selected = tap.assets(self.release)
        updated = tap.render(self.formula, "9999.0.0", selected)
        self.assertIn('release = "9999.0.0"', updated)
        for target in tap.TARGETS:
            digest = selected[f"tplr-9999.0.0-{target}.tar.gz"][1]
            self.assertIn(f'{target}.tar.gz"\n      sha256 "{digest}"', updated)
        self.assertEqual(tap.render(updated, "9999.0.0", selected), updated)
        with self.assertRaises(ValueError):
            tap.render(updated, "9998.1.1", selected)
        with self.assertRaises(ValueError):
            tap.render(updated.replace(digest, "a" * 64), "9999.0.0", selected)
        with self.assertRaises(ValueError):
            tap.render(self.formula.replace("x86_64", "invalid"), "9999.0.0", selected)

    def test_update_verifies_every_download_before_atomic_replacement(self):
        with tempfile.TemporaryDirectory() as directory:
            formula = Path(directory) / "tplr.rb"
            formula.write_text(self.formula)
            with (patch.object(tap, "FORMULA", formula),
                  patch.object(tap, "latest", return_value=self.release),
                  patch.object(tap, "urlopen", side_effect=self.download) as fetch):
                for url in self.downloads:
                    with self.subTest(url=url), patch.dict(self.downloads, {url: b"bad"}):
                        with self.assertRaises(ValueError):
                            tap.reconcile(False)
                        self.assertEqual(formula.read_text(), self.formula)
                fetch.reset_mock()
                tap.reconcile(False)
                self.assertEqual(fetch.call_count, 8)
                current = formula.stat()
                tap.reconcile(False)
                self.assertEqual(formula.stat(), current)
                self.assertEqual(fetch.call_count, 8)

    def download(self, url, timeout):
        return io.BytesIO(self.downloads[url])

    def test_remote_check_enforces_release_minimum_and_never_writes(self):
        remote = tap.render(self.formula, "9999.0.0", tap.assets(self.release))
        with (patch.object(tap, "latest", return_value=self.release),
              patch.object(tap, "urlopen", side_effect=self.download),
              patch.object(tap, "api", return_value=(remote, False)) as api,
              patch.object(tap.os, "replace") as write):
            tap.reconcile(True)
            tap.reconcile(True, "9999.0.0")
            tap.reconcile(True, "1.0.0")
            with self.assertRaises(ValueError):
                tap.reconcile(True, "9999.0.1")
            api.return_value = (self.formula, False)
            with self.assertRaises(ValueError):
                tap.reconcile(True)
            write.assert_not_called()

    def test_wait_retries_remote_check_and_times_out(self):
        with (patch.object(tap.sys, "argv", ["reconcile", "--check", "--wait-seconds", "120"]),
              patch.object(tap.time, "sleep") as sleep,
              patch.object(tap.time, "monotonic", side_effect=[0, 1, 0, 121]),
              patch.object(tap, "reconcile", side_effect=[OSError(), None, ValueError()])):
            self.assertEqual(tap.main(), 0)
            sleep.assert_called_once_with(119)
            self.assertEqual(tap.main(), 1)
