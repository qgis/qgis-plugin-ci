#! /usr/bin/env python

# standard library
import logging
import shutil
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

# 3rd party
import yaml

# project
from qgispluginci import cli
from qgispluginci.exceptions import TranslationTokenError
from qgispluginci.parameters import Parameters
from qgispluginci.translation import Translation
from qgispluginci.translation_clients.baseclient import (
    I18nPlatform,
    platform_from_tokens,
)

# Tests
from test.utils import remove_translation_files


# Logging
logger = logging.getLogger(__name__)


class TestLocalTranslation(unittest.TestCase):
    """Translation with only local TS files."""

    def setUp(self):
        self.parameters = Parameters.make_from(
            path_to_config_file=Path("test/fixtures/.qgis-plugin-ci")
        )

    def make_translation(self, i18n_folder: Path) -> Translation:
        translation = Translation(self.parameters)
        self.assertIsNone(translation.i18n_client)
        translation.i18n_folder = i18n_folder
        translation.ts_file = str(i18n_folder / Path(translation.ts_file).name)
        return translation

    def test_update_strings_empty_ts_file(self):
        """An existing empty TS file, or a missing i18n folder, must not fail."""
        with TemporaryDirectory() as tmp_dir:
            for create_empty_file in (True, False):
                i18n_folder = Path(tmp_dir) / f"i18n_{create_empty_file}"
                translation = self.make_translation(i18n_folder)
                ts_file = Path(translation.ts_file)
                if create_empty_file:
                    ts_file.parent.mkdir()
                    ts_file.touch()

                translation.update_strings()

                content = ts_file.read_text()
                self.assertIn("<TS", content)
                self.assertIn("some UTF-8 translation", content)

    def test_update_strings_all_languages(self):
        """The TS file of each language is created, the source one included."""
        with TemporaryDirectory() as tmp_dir:
            i18n_folder = Path(tmp_dir) / "i18n"
            translation = self.make_translation(i18n_folder)

            translation.update_strings(all_languages=True)

            resource = self.parameters.i18n_resource_name
            expected = {
                f"{resource}_{lang}.ts"
                for lang in [
                    self.parameters.translation_source_language,
                    *self.parameters.translation_languages,
                ]
            }
            self.assertEqual(expected, {f.name for f in i18n_folder.glob("*.ts")})
            for ts_file in i18n_folder.glob("*.ts"):
                self.assertIn("some UTF-8 translation", ts_file.read_text())

            # language attributes, from the file name, except for the source file
            source = self.parameters.translation_source_language
            for ts_file in i18n_folder.glob("*.ts"):
                lang = ts_file.stem.rsplit("_", 1)[1]
                content = ts_file.read_text()
                if lang == source:
                    self.assertNotIn("language=", content)
                else:
                    self.assertIn(
                        f'language="{lang}" sourcelanguage="{source}"', content
                    )

    def test_update_strings_existing_ts_file(self):
        """An existing TS file of a language not in translation_languages is updated."""
        with TemporaryDirectory() as tmp_dir:
            i18n_folder = Path(tmp_dir) / "i18n"
            i18n_folder.mkdir()
            translation = self.make_translation(i18n_folder)
            resource = self.parameters.i18n_resource_name
            self.assertNotIn("es", self.parameters.translation_languages)
            extra_ts_file = i18n_folder / f"{resource}_es.ts"
            extra_ts_file.write_text(
                '<?xml version="1.0" encoding="utf-8"?>\n'
                '<!DOCTYPE TS>\n<TS version="2.1">\n</TS>\n'
            )
            other_ts_file = i18n_folder / "other_resource_es.ts"
            other_ts_file.write_text("unchanged")

            translation.update_strings(all_languages=True)

            content = extra_ts_file.read_text()
            self.assertIn("some UTF-8 translation", content)
            self.assertIn('language="es" sourcelanguage="en"', content)
            self.assertEqual("unchanged", other_ts_file.read_text())

    def test_update_strings_obsolete(self):
        """Obsolete strings are kept in the language TS files only."""
        with TemporaryDirectory() as tmp_dir:
            i18n_folder = Path(tmp_dir) / "i18n"
            i18n_folder.mkdir()
            translation = self.make_translation(i18n_folder)
            resource = self.parameters.i18n_resource_name
            lang = self.parameters.translation_languages[0]
            source_ts_file = Path(translation.ts_file)
            language_ts_file = i18n_folder / f"{resource}_{lang}.ts"
            for ts_file in (source_ts_file, language_ts_file):
                ts_file.write_text(
                    '<?xml version="1.0" encoding="utf-8"?>\n'
                    '<!DOCTYPE TS>\n<TS version="2.1">\n<context>\n'
                    "<name>RemovedContext</name>\n<message>\n"
                    "<source>a removed string</source>\n"
                    "<translation>its translation</translation>\n"
                    "</message>\n</context>\n</TS>\n"
                )

            translation.update_strings(all_languages=True)

            content = source_ts_file.read_text()
            self.assertIn("some UTF-8 translation", content)
            self.assertNotIn("a removed string", content)

            content = language_ts_file.read_text()
            self.assertIn("some UTF-8 translation", content)
            self.assertIn("a removed string", content)
            self.assertIn(
                '<translation type="vanished">its translation</translation>', content
            )

    def test_i18n_folder(self):
        """The TS and QM files are in the i18n_folder, relative to the plugin folder."""
        with TemporaryDirectory() as tmp_dir:
            plugin_path = Path(tmp_dir) / self.parameters.plugin_path
            # without the TS files written in the plugin by other tests, like Transifex ones
            remove_translation_files(self.parameters)
            shutil.copytree(self.parameters.plugin_path, plugin_path)
            definition = yaml.safe_load(
                Path("test/fixtures/.qgis-plugin-ci").read_text()
            )
            definition["plugin_path"] = str(plugin_path)
            definition["i18n_folder"] = "resources/i18n"
            parameters = Parameters(definition)
            translation = Translation(parameters)
            i18n_folder = plugin_path / "resources" / "i18n"
            self.assertEqual(i18n_folder, translation.i18n_folder)

            translation.update_strings(all_languages=True)

            resource = parameters.i18n_resource_name
            self.assertEqual(
                {
                    f"{resource}_{lang}.ts"
                    for lang in [
                        parameters.translation_source_language,
                        *parameters.translation_languages,
                    ]
                },
                {f.name for f in i18n_folder.glob("*.ts")},
            )
            self.assertFalse((plugin_path / "i18n").exists())

            if shutil.which(parameters.lrelease_path):
                translation.compile_strings()
                self.assertEqual(
                    {f.with_suffix(".qm").name for f in i18n_folder.glob("*.ts")},
                    {f.name for f in i18n_folder.glob("*.qm")},
                )

    def test_set_ts_language(self):
        """The language is read from the file name, existing attributes are kept."""
        translation = Translation(self.parameters)
        resource = self.parameters.i18n_resource_name
        cases = {
            # file name, <TS> tag before -> <TS> tag after
            f"{resource}_fr.ts": (
                '<TS version="2.1">',
                '<TS version="2.1" language="fr" sourcelanguage="en">',
            ),
            f"{resource}_pt_BR.ts": (
                '<TS version="2.1" language="">',
                '<TS version="2.1" language="pt_BR" sourcelanguage="en">',
            ),
            f"{resource}_de.ts": (
                '<TS version="2.1" language="de_CH" sourcelanguage="fr">',
                '<TS version="2.1" language="de_CH" sourcelanguage="fr">',
            ),
            "other_file_it.ts": (
                '<TS version="2.1">',
                '<TS version="2.1">',
            ),
        }
        with TemporaryDirectory() as tmp_dir:
            for name, (before, after) in cases.items():
                with self.subTest(name=name):
                    ts_file = Path(tmp_dir) / name
                    ts_file.write_text(
                        f'<?xml version="1.0" encoding="utf-8"?>\n{before}\n</TS>\n'
                    )
                    translation.set_ts_language(ts_file)
                    self.assertIn(after, ts_file.read_text())


class TestTranslationTokens(unittest.TestCase):
    """The translation platform, from the token given."""

    def setUp(self):
        self.parameters = Parameters.make_from(
            path_to_config_file=Path("test/fixtures/.qgis-plugin-ci")
        )

    def test_platform_from_tokens(self):
        self.assertEqual(
            ("tx", I18nPlatform.Transifex), platform_from_tokens(transifex_token="tx")
        )
        self.assertEqual(
            ("wl", I18nPlatform.Weblate), platform_from_tokens(weblate_token="wl")
        )
        # no token: only local files, the platform is not used
        self.assertEqual((None, I18nPlatform.Transifex), platform_from_tokens())

        with self.assertRaises(TranslationTokenError):
            platform_from_tokens(transifex_token="tx", weblate_token="wl")
        with self.assertRaises(TranslationTokenError):
            platform_from_tokens(required=True)

    def test_from_tokens(self):
        """The client of the platform of the token is created."""
        with (
            mock.patch.object(Translation, "_create_transifex_client") as transifex,
            mock.patch.object(Translation, "_create_weblate_client") as weblate,
        ):
            translation = Translation.from_tokens(self.parameters, weblate_token="wl")
            weblate.assert_called_once_with("wl")
            transifex.assert_not_called()
            self.assertIs(weblate.return_value, translation.i18n_client)

            weblate.reset_mock()
            translation = Translation.from_tokens(
                self.parameters, transifex_token="tx", create_project=False
            )
            transifex.assert_called_once_with("tx", False)
            weblate.assert_not_called()
            self.assertIs(transifex.return_value, translation.i18n_client)

    def test_from_tokens_invalid(self):
        """One token is required, not both."""
        for tokens in ({}, {"transifex_token": "tx", "weblate_token": "wl"}):
            with self.subTest(tokens=tokens), self.assertRaises(TranslationTokenError):
                Translation.from_tokens(self.parameters, **tokens)

    def test_cli_tokens_error(self):
        """The CLI exits with a usage error, for both tokens or none."""
        for arguments in (
            ["push-translation"],
            ["push-translation", "--transifex-token", "tx", "--weblate-token", "wl"],
            ["release", "1.0.0", "--transifex-token", "tx", "--weblate-token", "wl"],
        ):
            with (
                self.subTest(arguments=arguments),
                mock.patch.object(sys, "argv", ["qgis-plugin-ci", *arguments]),
                mock.patch("qgispluginci.cli.release") as release,
                mock.patch.object(Translation, "push") as push,
                self.assertRaises(SystemExit) as context,
            ):
                cli.cli()
            self.assertEqual(2, context.exception.code)
            release.assert_not_called()
            push.assert_not_called()


if __name__ == "__main__":
    unittest.main()
