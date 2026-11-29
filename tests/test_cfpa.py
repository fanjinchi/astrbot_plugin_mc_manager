import json
import os
import tempfile
import unittest
from unittest import mock

from kb import cfpa

ZIP_NAME = "Minecraft-Mod-Language-Modpack-1-19.zip"


class FetchZipCacheTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cache_dir = os.path.join(self.tmp.name, "cfpa")
        os.makedirs(self.cache_dir)
        self.cached = os.path.join(self.cache_dir, ZIP_NAME)

    def write_cache(self, data=b"cached package", md5_text=None):
        with open(self.cached, "wb") as fh:
            fh.write(data)
        if md5_text is not None:
            with open(self.cached + ".md5", "w", encoding="utf-8") as fh:
                fh.write(md5_text)

    def fetch(self, allow_download=True):
        return cfpa.fetch_zip("1.19", self.tmp.name, allow_download=allow_download, log=lambda _: None)

    def test_mirror_md5_match_skips_network(self):
        self.write_cache()
        with mock.patch.object(cfpa, "_md5_file", return_value="aaa"), \
             mock.patch.object(cfpa, "_mirror_md5", return_value="aaa") as mirror, \
             mock.patch.object(cfpa, "_github_md5") as github, \
             mock.patch.object(cfpa, "_github_download") as gh_dl, \
             mock.patch.object(cfpa, "_mirror_download") as mirror_dl:
            path, info = self.fetch()
        self.assertEqual(path, self.cached)
        self.assertEqual(info["tag"], "本地缓存")
        mirror.assert_called_once()
        github.assert_not_called()
        gh_dl.assert_not_called()
        mirror_dl.assert_not_called()

    def test_github_md5_match_skips_download(self):
        self.write_cache()
        with mock.patch.object(cfpa, "_md5_file", return_value="bbb"), \
             mock.patch.object(cfpa, "_mirror_md5", return_value="aaa"), \
             mock.patch.object(cfpa, "_github_md5", return_value="bbb"), \
             mock.patch.object(cfpa, "_github_download") as gh_dl, \
             mock.patch.object(cfpa, "_mirror_download") as mirror_dl:
            path, info = self.fetch()
        self.assertEqual(path, self.cached)
        self.assertEqual(info["md5"], "bbb")
        gh_dl.assert_not_called()
        mirror_dl.assert_not_called()

    def test_mismatch_downloads_then_falls_back_to_cache(self):
        self.write_cache()
        with mock.patch.object(cfpa, "_md5_file", return_value="bbb"), \
             mock.patch.object(cfpa, "_mirror_md5", return_value="aaa"), \
             mock.patch.object(cfpa, "_github_md5", return_value="ccc"), \
             mock.patch.object(cfpa, "_github_download", return_value=(None, {})) as gh_dl, \
             mock.patch.object(cfpa, "_mirror_download", return_value=(None, {})) as mirror_dl:
            path, _ = self.fetch()
        self.assertEqual(path, self.cached)
        gh_dl.assert_called_once()
        mirror_dl.assert_called_once()

    def test_sidecar_used_when_remotes_unavailable(self):
        self.write_cache(md5_text="ddd")
        with mock.patch.object(cfpa, "_md5_file", return_value="ddd"), \
             mock.patch.object(cfpa, "_mirror_md5", return_value=""), \
             mock.patch.object(cfpa, "_github_md5", return_value="") as github, \
             mock.patch.object(cfpa, "_github_download") as gh_dl, \
             mock.patch.object(cfpa, "_mirror_download") as mirror_dl:
            path, info = self.fetch()
        self.assertEqual(path, self.cached)
        self.assertEqual(info["md5"], "ddd")
        github.assert_called_once()
        gh_dl.assert_not_called()
        mirror_dl.assert_not_called()

    def test_mirror_md5_parses_listing(self):
        listing = b'<a href="1.19.md5">1.19.md5</a>'
        with mock.patch.object(
            cfpa,
            "_http_get",
            side_effect=[listing, b"67C67C61576F07BC50151ADB7D4C7E9A"],
        ) as http_get:
            md5 = cfpa._mirror_md5("1.19.md5", lambda _: None)
        self.assertEqual(md5, "67c67c61576f07bc50151adb7d4c7e9a")
        self.assertEqual(http_get.call_count, 2)

    def test_github_md5_parses_api(self):
        api = json.dumps({
            "assets": [{
                "name": "1.19.md5",
                "browser_download_url": "https://example.invalid/1.19.md5",
            }],
        }).encode()
        with mock.patch.object(
            cfpa,
            "_http_get",
            side_effect=[api, b"4BBB87D1ECACD896B6983E288D992B36"],
        ) as http_get:
            md5 = cfpa._github_md5("1.19.md5", lambda _: None)
        self.assertEqual(md5, "4bbb87d1ecacd896b6983e288d992b36")
        self.assertEqual(http_get.call_count, 2)

    def test_mirror_update_downloads_new_package(self):
        self.write_cache()
        with mock.patch.object(cfpa, "_md5_file", return_value="aaa"), \
             mock.patch.object(cfpa, "_mirror_md5", return_value="ccc"), \
             mock.patch.object(cfpa, "_github_md5", return_value=""), \
             mock.patch.object(cfpa, "_github_download", return_value=(None, {})), \
             mock.patch.object(
                 cfpa, "_mirror_download",
                 return_value=(b"new package", {"md5": "ccc", "tag": "bmclapi"}),
             ) as mirror_dl:
            path, info = self.fetch()
        self.assertEqual(path, self.cached)
        self.assertEqual(info["tag"], "bmclapi")
        mirror_dl.assert_called_once()
        with open(self.cached + ".md5", encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "ccc")

    def test_no_cache_downloads(self):
        with mock.patch.object(cfpa, "_github_download", return_value=(None, {})), \
             mock.patch.object(
                 cfpa, "_mirror_download",
                 return_value=(b"new package", {"md5": "eee", "tag": "bmclapi"}),
             ) as mirror_dl:
            path, info = self.fetch()
        self.assertEqual(path, self.cached)
        self.assertEqual(info["tag"], "bmclapi")
        mirror_dl.assert_called_once()

    def test_no_download_when_disabled(self):
        self.write_cache()
        with mock.patch.object(cfpa, "_mirror_md5") as mirror, \
             mock.patch.object(cfpa, "_github_md5") as github, \
             mock.patch.object(cfpa, "_github_download") as gh_dl:
            path, _ = self.fetch(allow_download=False)
        self.assertEqual(path, self.cached)
        mirror.assert_not_called()
        github.assert_not_called()
        gh_dl.assert_not_called()
