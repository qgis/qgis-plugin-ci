import logging
import re
import subprocess
import sys
from pathlib import Path

from qgispluginci.exceptions import (
    TranslationFailed,
)
from qgispluginci.parameters import Parameters
from qgispluginci.translation_clients.baseclient import (
    DEFAULT_PLATFORM,
    BaseClient,
    I18nPlatform,
    TranslationConfig,
    platform_from_tokens,
)


# GLOBALS
logger = logging.getLogger(__name__)


class Translation:
    def __init__(
        self,
        parameters: Parameters,
        i18n_api_token: str | None = None,
        create_project: bool = True,
        platform: I18nPlatform = DEFAULT_PLATFORM,
    ):
        """
        Parameters
        ----------
        parameters:

        i18n_api_token:
            API token of the translation platform.
            If given, the platform is used to push and pull the TS files.
            Without any token, only local TS and QM files can be handled.

        create_project:
            if True, it will create the project, resource and language on Transifex.
            Not used with Weblate.

        platform:
            The translation platform of the token.

        """
        self.parameters = parameters

        resource_name = self.parameters.i18n_resource_name
        lang = self.parameters.translation_source_language
        self.i18n_folder = self.parameters.i18n_path
        self.ts_file = f"{self.i18n_folder}/{resource_name}_{lang}.ts"

        self.i18n_client = None

        if not i18n_api_token:
            # Only local TS and QM files are handled
            return

        # ValueError for an unknown platform
        platform = I18nPlatform(platform)
        if platform == I18nPlatform.Transifex:
            self.i18n_client = self._create_transifex_client(
                i18n_api_token, create_project
            )
        elif platform == I18nPlatform.Weblate:
            self.i18n_client = self._create_weblate_client(i18n_api_token)

    @classmethod
    def from_tokens(
        cls,
        parameters: Parameters,
        transifex_token: str | None = None,
        weblate_token: str | None = None,
        create_project: bool = True,
    ) -> "Translation":
        """Translation with the client of the platform of the token given.

        One token is required, Transifex or Weblate.

        Raises
        ------
        TranslationTokenError
            If both tokens are given, or none.
        """
        token, platform = platform_from_tokens(
            transifex_token, weblate_token, required=True
        )
        return cls(
            parameters,
            i18n_api_token=token,
            create_project=create_project,
            platform=platform,
        )

    def _create_transifex_client(
        self, api_token: str, create_project: bool
    ) -> BaseClient:
        try:
            from qgispluginci.translation_clients.transifex import TransifexClient
        except ImportError as exc:
            raise ImportError(
                "The Transifex support is optional and its dependencies are not installed. "
                "Install them with: pip install 'qgis-plugin-ci[transifex]'"
            ) from exc

        config = TranslationConfig(
            api_token=api_token,
            organization_name=self.parameters.transifex_organization,
            project_slug=self.parameters.i18n_project,
            repository_url=self.parameters.repository_url,
            source_language_code=self.parameters.translation_source_language,
            resource_file_path=self.ts_file,
            resource_slug=self.parameters.i18n_resource_name,
        )
        return TransifexClient(config, self.update_strings, create_project)

    def _create_weblate_client(self, api_token: str) -> BaseClient:
        try:
            from qgispluginci.translation_clients.weblate import WeblateClient
        except ImportError as exc:
            raise ImportError(
                "The Weblate support is optional and its dependencies are not installed. "
                "Install them with: pip install 'qgis-plugin-ci[weblate]'"
            ) from exc

        # "project/component", like wlc. Without a component, the project slug is used.
        project, _, component = self.parameters.i18n_project.partition("/")
        config = TranslationConfig(
            api_token=api_token,
            api_url=self.parameters.weblate_url,
            organization_name="",
            project_slug=project,
            repository_url=self.parameters.repository_url,
            source_language_code=self.parameters.translation_source_language,
            resource_file_path=self.ts_file,
            resource_slug=component or project,
        )
        # Weblate projects and components are not created by qgis-plugin-ci
        return WeblateClient(config, self.update_strings, create_project=False)

    def _language_ts_files(self) -> list[str]:
        """
        TS files of the translation languages and the existing TS files of the
        resource, even for languages not in `translation_languages`, as Transifex
        does when pulling. The source language is excluded.
        """
        prefix = f"{self.parameters.i18n_resource_name}_"
        languages = list(self.parameters.translation_languages)
        for ts_file in sorted(self.i18n_folder.glob(f"{prefix}*.ts")):
            lang = ts_file.stem[len(prefix) :]
            if lang not in languages:
                languages.append(lang)
        return [
            str(self.i18n_folder / f"{prefix}{lang}.ts")
            for lang in languages
            if lang != self.parameters.translation_source_language
        ]

    def update_strings(self, all_languages: bool = False):
        """
        Update TS files from plugin source strings.

        The plugin folder is given to pylupdate, which reads all .py and .ui files in it.

        Parameters
        ----------
        all_languages:
            If True, the TS file of each language in `translation_languages`, and
            any existing TS file of the resource, is updated too, otherwise only
            the TS file of the source language.
        """
        # The source TS file is a template without translations: its obsolete
        # strings are dropped.
        self._run_pylupdate([self.ts_file], no_obsolete=True)

        output_ts_file = Path(self.ts_file)
        ts_file_contents = output_ts_file.read_text()
        # Since the source language sent to Transifex is English, and it has two plural forms,
        # the produced output must have the `<numerusform />` tag twice.
        ts_file_contents = ts_file_contents.replace(
            "<numerusform></numerusform>",
            "<numerusform></numerusform><numerusform></numerusform>",
        )
        output_ts_file.write_text(ts_file_contents)

        if not all_languages:
            return

        # The obsolete strings of the language TS files are kept, with their
        # translation, as "vanished": they can be reused in Qt Linguist if the
        # source string is slightly changed, or restored.
        # lrelease ignores them, they are not in the QM files.
        language_ts_files = self._language_ts_files()
        if not language_ts_files:
            return
        self._run_pylupdate(language_ts_files, no_obsolete=False)

        # pylupdate does not set the language, it is needed by Qt Linguist
        for ts_file in language_ts_files:
            self.set_ts_language(Path(ts_file))

    def _run_pylupdate(self, ts_files: list[str], no_obsolete: bool) -> None:
        """Run pylupdate on the plugin folder, to update the given TS files."""
        cmd = [self.parameters.pylupdate_path]
        if logger.isEnabledFor(logging.DEBUG):
            cmd.append("--verbose")
        if no_obsolete:
            cmd.append("--no-obsolete")
        for ts_file in map(Path, ts_files):
            # pylupdate6 creates the TS file, but refuses an existing empty one
            ts_file.parent.mkdir(parents=True, exist_ok=True)
            if ts_file.is_file() and ts_file.stat().st_size == 0:
                ts_file.unlink()
            cmd += ["--ts", str(ts_file)]
        cmd.append(self.parameters.plugin_path)

        logger.debug(f"Generating TS file(s): {' '.join(cmd)}")
        try:
            output = subprocess.run(cmd, capture_output=True, text=True)
        except FileNotFoundError:
            logger.error(
                f"'{self.parameters.pylupdate_path}' executable not found. "
                "It is provided by PyQt, install it with: "
                "pip install 'qgis-plugin-ci[pyqt]' "
                "or set 'pylupdate_path' in the configuration.",
                exc_info=TranslationFailed(),
            )
            sys.exit(1)

        if output.returncode != 0:
            logger.error(
                f"Translation failed: {output.stderr}", exc_info=TranslationFailed()
            )
            sys.exit(1)
        logger.info(f"Successfully run pylupdate: {output.stdout}")

    def set_ts_language(self, ts_file: Path):
        """Set the language attributes of a TS file, from its name: <resource>_<lang>.ts"""
        prefix = f"{self.parameters.i18n_resource_name}_"
        if not ts_file.stem.startswith(prefix):
            return

        attributes = {
            "language": ts_file.stem[len(prefix) :],
            "sourcelanguage": self.parameters.translation_source_language,
        }

        content = ts_file.read_text(encoding="utf-8")
        match = re.search(r"<TS\b([^>]*)>", content)
        if not match:
            return
        tag_attributes = match.group(1)
        for name, value in attributes.items():
            if not re.search(rf"\b{name}=\"[^\"]+\"", tag_attributes):
                # remove an empty attribute, if any, before adding it
                tag_attributes = re.sub(rf"\s*\b{name}=\"\"", "", tag_attributes)
                tag_attributes += f' {name}="{value}"'
        content = content[: match.start(1)] + tag_attributes + content[match.end(1) :]
        ts_file.write_text(content, encoding="utf-8")

    def compile_strings(self):
        """
        Compile TS file into QM files
        """
        cmd = [self.parameters.lrelease_path]
        cmd += sorted(str(file) for file in self.i18n_folder.glob("*.ts"))
        if not logger.isEnabledFor(logging.DEBUG):
            cmd.append("-silent")
        logger.debug(f"Compiling TS into QM : {' '.join(cmd)}")
        output = subprocess.run(cmd, capture_output=True, text=True)
        if output.returncode != 0:
            logger.error(
                f"Translation failed: {output.stderr}", exc_info=TranslationFailed()
            )
            sys.exit(1)
        else:
            logger.info(f"Successfully run lrelease: {output.stdout}")

    def pull(self):
        """
        Pull TS files from Transifex
        """
        resource = self.i18n_client.get_resource()
        existing_langs = self.i18n_client.list_languages()
        logger.info(
            f"{len(existing_langs)} languages found for resource {resource}:"
            f" ({existing_langs})"
        )
        for lang in self.parameters.translation_languages:
            if lang not in existing_langs:
                logger.debug(f"Creating missing language: {lang}")
                try:
                    self.i18n_client.create_language(
                        language_code=lang,
                    )
                except NotImplementedError:
                    # Weblate: languages are added on the platform
                    logger.warning(
                        f"Language '{lang}' not found on the translation platform, "
                        "add it there to pull it."
                    )
                    continue
                existing_langs.append(lang)
        for lang in existing_langs:
            ts_file = str(
                self.i18n_folder / f"{self.parameters.i18n_resource_name}_{lang}.ts"
            )
            logger.debug(f"Downloading translation file: {ts_file}")
            self.i18n_client.get_translation(
                language_code=lang,
                path_to_output_file=ts_file,
            )

    def push(self):
        self.i18n_client.get_resource()
        logger.debug(
            f"Pushing resource: {self.parameters.i18n_resource_name} "
            f"with file {self.ts_file}"
        )
        self.i18n_client.update_source_translation()
