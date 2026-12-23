#! /usr/bin/env python

# standard
import difflib
import filecmp
import os
import unittest
import urllib.request
from pathlib import Path
from tempfile import mkstemp

# 3rd party
from github import Github, GithubException

# Project
from qgispluginci.exceptions import GithubReleaseNotFound
from qgispluginci.parameters import Parameters
from qgispluginci.release import release
from qgispluginci.translation import Translation
from qgispluginci.translation_clients.baseclient import I18nPlatform
from qgispluginci.utils import replace_in_file

# Tests
from test.test_release import RELEASE_VERSION_TEST
from test.utils import (
    can_skip_test_github,
    can_skip_test_transifex,
    remove_translation_files,
)


@unittest.skipIf(can_skip_test_github(), "Missing github_token")
class TestReleaseGithub(unittest.TestCase):
    """Releases uploaded to GitHub, on the qgis/qgis-plugin-ci repository."""

    def setUp(self):
        self.qgis_plugin_config_params = Parameters.make_from(
            path_to_config_file=Path("test/fixtures/.qgis-plugin-ci")
        )
        self.tx_api_token = os.getenv("tx_api_token")
        self.github_token = os.getenv("github_token")
        self.repo = Github(self.github_token).get_repo("qgis/qgis-plugin-ci")
        self.clean_assets()

    def tearDown(self):
        remove_translation_files(self.qgis_plugin_config_params)
        self.clean_assets()

    def clean_assets(self):
        try:
            rel = self.repo.get_release(id=RELEASE_VERSION_TEST)
        except GithubException:
            raise GithubReleaseNotFound(f"Release {RELEASE_VERSION_TEST} not found")  # noqa: B904
        print("deleting release assets")
        for asset in rel.get_assets():
            print(f"  delete {asset.name}")
            asset.delete_asset()

    @unittest.skipIf(can_skip_test_transifex(), "Missing tx_api_token")
    def test_release_with_transifex(self):
        Translation(
            self.qgis_plugin_config_params,
            i18n_api_token=self.tx_api_token,
            platform=I18nPlatform.Transifex,
        )
        release(
            self.qgis_plugin_config_params,
            RELEASE_VERSION_TEST,
            i18n_api_token=self.tx_api_token,
            i18n_platform=I18nPlatform.Transifex,
        )

    def test_release_upload_github(self):
        release(
            self.qgis_plugin_config_params,
            RELEASE_VERSION_TEST,
            github_token=self.github_token,
            upload_plugin_repo_github=True,
        )

        # check the custom plugin repo
        _, xml_repo = mkstemp(suffix=".xml")
        url = f"https://github.com/qgis/qgis-plugin-ci/releases/download/{RELEASE_VERSION_TEST}/plugins.xml"
        print(f"retrieve repo from {url}")
        urllib.request.urlretrieve(url, xml_repo)
        replace_in_file(
            xml_repo,
            r"<update_date>[^<]+<\/update_date>",
            "<update_date>__TODAY__</update_date>",
        )

        replace_in_file(
            xml_repo,
            r'generator_version="[^"]+"',
            'generator_version="__GENERATOR_VERSION__"',
        )

        if not filecmp.cmp("test/plugins.xml.expected", xml_repo, shallow=False):
            with open("test/plugins.xml.expected") as f:
                text1 = f.readlines()
            with open(xml_repo) as f:
                text2 = f.readlines()
            self.assertFalse(True, "\n".join(difflib.unified_diff(text1, text2)))

        # compare archive file size
        gh_release = self.repo.get_release(id=RELEASE_VERSION_TEST)
        archive_name = self.qgis_plugin_config_params.archive_name(RELEASE_VERSION_TEST)
        fs = os.path.getsize(archive_name)
        print("size: ", fs)
        self.assertGreater(fs, 0, "archive file size must be > 0")
        found = False
        for a in gh_release.get_assets():
            if a.name == archive_name:
                found = True
                self.assertEqual(fs, a.size, "asset size doesn't march archive size.")
                break
        self.assertTrue(found, "asset not found")


if __name__ == "__main__":
    unittest.main()
