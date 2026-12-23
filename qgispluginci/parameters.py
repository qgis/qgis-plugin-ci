#! python3  # noqa E265

"""
Parameters management.
"""

# ############################################################################
# ########## Libraries #############
# ##################################

# standard library
import configparser
import logging
import re
import sys
import tomllib
from argparse import Namespace
from collections.abc import Callable, Iterator
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import yaml

# 3rd party
from slugify import slugify

# package
from qgispluginci.exceptions import ConfigurationNotFound
from qgispluginci.utils import set_datetime_zoneinfo


# ############################################################################
# ########## Globals #############
# ################################


DASH_WARNING = "Dash in the plugin name is causing issues with QGIS plugin manager"

logger = logging.getLogger(__name__)


# ############################################################################
# ########## Classes #############
# ################################


class Parameters:
    """
    Attributes
    ----------
    plugin_path: str
        The directory of the source code in the repository.
        Defaults to: `slugify(plugin_name)`

    github_organization_slug: str
        The organization slug on SCM host (e.g. GitHub) and translation platform (e.g. Transifex).

    project_slug: str
        The project slug on SCM host (e.g. GitHub) and translation platform (e.g. Transifex).

    transifex_organization: str
        The organization name in Transifex
        Defaults to: the GitHub organization slug

    i18n_project: str
        The project on the translation platform (Transifex or Weblate),
        which can be different from the one on GitHub.
        On Weblate, it is ``<project>/<component>``, like wlc.
        Without a component, the component has the same slug as the project.
        Defaults to: the project_slug

    weblate_url: str
        The Weblate API URL.
        Defaults to: https://hosted.weblate.org/api/

    i18n_resource_name: str
        The resource name: used for the TS files names (``<i18n_resource_name>_<lang>.ts``)
        It is also used as the resource in Transifex.
        Defaults to: the project_slug

    i18n_folder: str
        The folder of the TS and QM files, relative to the plugin_path.
        Defaults to: 'i18n'

    translation_source_language:
        The source language for translations.
        Defaults to: 'en'

    translation_languages:
        List of the languages the plugin is translated into, e.g. ``[fr, de]``.
        With ``update-translation``, a TS file ``<i18n_resource_name>_<lang>.ts`` is created
        or updated for each language, the source language excluded. The existing TS files
        are updated too, even for languages not in this list.
        With ``pull-translation``, the languages missing in Transifex are created.
        Defaults to: an empty list

    changelog_include:
        If the changelog must be added when releasing a version AND if there is a CHANGELOG.md file
        Defaults to True

    changelog_path:
        Path to the CHANGELOG.md relative to the configuration file. Defaults to CHANGELOG.md

    changelog_number_of_entries:
        Number of changelog entries to add in the metdata.txt
        Defaults to 3

    create_datetime: datetime.datetime
        The date of creation of the plugin.
        The would be used in the custom repository XML.
        Format: YYYY-MM-DD

    repository_plugin_id: str
        The plugin identifier in the repository where it is published or is intended to be published.
        Defaults to None.

    repository_plugin_url: str
        Base URL used to build the plugin download hyperlink in the custom plugins repository
        plugins.xml.
        Can be overriden with the CLI option -u / --plugin-repo-url.
        Defaults to None.

    lrelease_path: str
        The path of lrelease executable.
        Defaults to `lrelease`.

    rcc_path: str
        The path of rcc executable, used to compile .qrc resources files.
        Defaults to `rcc`.

    pylupdate_path: str
        The path of pylupdate executable.
        Defaults to `pylupdate6`.

    timezone: str
        The timezone for the plugin creation date. Defaults to: `UTC`.

    use_project_slug_as_plugin_directory: bool
        If True, the `project_slug` is used for the plugin directory name in the installation.
        Defaults to False

    repository_url_raw: str
        Raw URL to source code repository. Used to determine absolute URL to resources like
        plugin's icon in the custom repository plugins.xml.
        Defaults to None.

    skip_security_rules:
        List of security rules to be skipped, identified by the rule's check code.
        Defaults to None.
    """

    @classmethod
    def make_from(
        cls,
        *,
        args: Any | None = None,
        path_to_config_file: Path | None = None,
        optional_configuration: bool = False,
    ) -> "Parameters":
        """
        Instantiate from a config file or by exploring the filesystem
        Accepts an argparse Namespace for backward compatibility.
        """
        supported_config_file_names = {
            "setup.cfg",
            ".qgis-plugin-ci",
            "pyproject.toml",
        }
        configuration_not_found = ConfigurationNotFound(
            ".qgis-plugin-ci or setup.cfg or pyproject.toml with a 'qgis-plugin-ci' section have not been found."
        )

        def load_config(path_to_config_file: Path, file_name: str) -> dict[str, Any]:
            if file_name == "setup.cfg":
                config = configparser.ConfigParser()
                config.read(path_to_config_file)
                arg_dict = dict(config.items("qgis-plugin-ci"))
            else:
                if file_name == ".qgis-plugin-ci":
                    with open(path_to_config_file) as fh:
                        arg_dict = yaml.safe_load(fh)
                elif file_name == "pyproject.toml":
                    with open(path_to_config_file, "rb") as fh:
                        contents = tomllib.load(fh)
                        arg_dict = contents["tool"]["qgis-plugin-ci"]
                else:
                    raise configuration_not_found
            return arg_dict

        def explore_config() -> dict[str, Any]:
            for file_name in supported_config_file_names:
                path_to_file = Path(file_name)
                if path_to_file.is_file():
                    try:
                        return load_config(path_to_file, path_to_file.name)
                    except (
                        ConfigurationNotFound,
                        configparser.NoSectionError,
                        KeyError,
                    ):
                        pass
            raise configuration_not_found

        if optional_configuration and not path_to_config_file:
            return cls({})

        if path_to_config_file:
            file_name = path_to_config_file.name

            if not (
                path_to_config_file.is_file()
                and file_name in supported_config_file_names
            ):
                raise configuration_not_found
            config_dict = load_config(path_to_config_file, file_name)
        else:
            config_dict = explore_config()
        return cls(config_dict)

    def __init__(self, definition: dict[str, Any]):

        # New parameters from version 3.0.0
        # TODO It will be removed later
        renamed_options = {
            "transifex_project": "i18n_project",
            "transifex_resource": "i18n_resource_name",
            "pylupdate5_path": "pylupdate_path",
        }
        for old_name, new_name in renamed_options.items():
            if old_name in definition:
                logger.warning(
                    f"The option '{old_name}' is not used anymore, "
                    f"it has been renamed to '{new_name}' since version 3.0.0. This parameter has no effect."
                )

        self.plugin_path = definition.get("plugin_path")
        self.changelog_path = definition.get("changelog_path", "CHANGELOG.md")

        if not self.plugin_path:
            # This tool can be used outside of a QGIS plugin to read a changelog file
            return

        get_metadata = self.collect_metadata()
        self.plugin_name = get_metadata("name")
        self.plugin_slug = slugify(self.plugin_name, separator="_")

        # fix directory in zip file
        self.use_project_slug_as_plugin_directory = definition.get(
            "use_project_slug_as_plugin_directory", False
        )
        # if not top level: force to use project slug
        if self.plugin_path.count("/") > 0:
            self.plugin_zip_directory = self.plugin_slug
        # otherwise use setting
        elif self.use_project_slug_as_plugin_directory:
            self.plugin_zip_directory = self.plugin_slug
        # we cannot force to use project_slug as it would be a breaking change for existing plugins
        # as this would lead to have 2 versions of the plugin (1 with the old directory name, 1 with the old one)
        else:
            self.plugin_zip_directory = self.plugin_path

        self.project_slug = definition.get("project_slug", self.plugin_slug)
        self.github_organization_slug = definition.get("github_organization_slug", "")
        self.repository_url_raw: str | None = definition.get("repository_url_raw")
        self.plugin_repo_url: str | None = definition.get("repository_plugin_url")

        self.transifex_organization = definition.get(
            "transifex_organization", self.github_organization_slug
        )
        self.translation_source_language = definition.get(
            "translation_source_language", "en"
        )
        self.translation_languages = definition.get("translation_languages", [])
        self.i18n_project = definition.get("i18n_project", self.project_slug)
        self.weblate_url = definition.get(
            "weblate_url", "https://hosted.weblate.org/api/"
        )
        self.i18n_resource_name = definition.get(
            "i18n_resource_name", self.project_slug
        )
        self.i18n_folder = definition.get("i18n_folder", "i18n")

        self.timezone = definition.get("timezone", "UTC")

        _rules_list = definition.get("skip_security_rules")
        # setup.cfg does not support automatically parsing lists
        if isinstance(_rules_list, str):
            _rules_list = [rule.strip() for rule in _rules_list.split(",")]
        self.skip_security_rules: dict | None = (
            {"skip_security_rules": _rules_list} if _rules_list else None
        )

        # depending on config file format, create date can be a date or a str
        _create_date_raw = definition.get("create_date", datetime.now(timezone.utc))
        if isinstance(_create_date_raw, str):
            _create_date_raw = date.fromisoformat(_create_date_raw)
        self.create_datetime: datetime = set_datetime_zoneinfo(
            input_datetime=_create_date_raw,
            config_timezone=self.timezone,
        )
        self.repository_plugin_id: str | None = definition.get("repository_plugin_id")

        self.lrelease_path = definition.get("lrelease_path", "lrelease")
        self.rcc_path = definition.get("rcc_path", "rcc")
        self.pylupdate_path = definition.get("pylupdate_path", "pylupdate6")

        changelog_include = definition.get("changelog_include", True)
        if isinstance(changelog_include, str):
            self.changelog_include = changelog_include.lower() in [
                "true",
                "1",
                "t",
                "y",
            ]
        else:
            self.changelog_include = changelog_include
        self.changelog_number_of_entries = definition.get(
            "changelog_number_of_entries", 3
        )

        # read from metadata
        self.about = get_metadata("about")
        self.author = get_metadata("author", "")
        self.description = get_metadata("description")
        self.qgis_maximum_version = get_metadata("qgisMaximumVersion", "")
        self.qgis_minimum_version = get_metadata("qgisMinimumVersion")
        self.icon = get_metadata("icon", "")
        self.tags = get_metadata("tags", "")
        self.experimental = get_metadata("experimental", False)
        self.deprecated = get_metadata("deprecated", False)
        self.issue_tracker = get_metadata("tracker")
        self.homepage = get_metadata("homepage", "")
        self.supports_server = get_metadata("server", False)

        if self.homepage == "":
            logger.warning(
                "Homepage is not given in the metadata. "
                "It is a mandatory information to publish "
                "the plugin on the QGIS official repository."
            )
        self.repository_url = get_metadata("repository")

        # check if slugs have not trailing slash
        if any(
            (
                isinstance(self.plugin_slug, str) and self.plugin_slug.endswith("/"),
                isinstance(self.project_slug, str) and self.project_slug.endswith("/"),
                isinstance(self.github_organization_slug, str)
                and self.github_organization_slug.endswith("/"),
            )
        ):
            logger.error(
                ValueError(
                    "The plugin, project or organization slugs must not have a trailing slash."
                )
            )

    @staticmethod
    def get_release_version_patterns() -> dict[str, re.Pattern]:
        return {
            "simple": r"\d+\.\d+$",
            "double": r"\d+\.\d+\.\d+$",
            "v2": r"^v\d+\.\d+$",
            "v3": r"^v\d+\.\d+\.\d+$",
            # See https://github.com/semver/semver/blob/master/semver.md#is-there-a-suggested-regular-expression-regex-to-check-a-semver-string
            "semver": r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$",
            "latest": r"^latest$",
        }

    @staticmethod
    def validate_args(args: Namespace) -> None:
        """
        Raise an exception just in case:
        - the user didn't opt-out of validation using the `--no-validation` flag; and
        - the value of `release_version` matches no supported pattern.
        """
        if not hasattr(args, "release_version") or not args.release_version:
            return

        if args.no_validation:
            logger.warning("Disabled release version validation.")
            return

        patterns = Parameters.get_release_version_patterns()
        semver_compliance = re.match(patterns.pop("semver"), args.release_version)

        if not semver_compliance:
            logger.warning(
                f"Be aware that '{args.release_version}' is not a semver-compliant "
                "version. It might still comply with acceptable practices."
            )

        if semver_compliance or any(
            re.match(other_pattern, args.release_version)
            for other_pattern in patterns.values()
        ):
            return

        raise ValueError(
            f"""
            Unable to validate the release version '{args.release_version}'.
            Please use a release version identifier such as '1.0.1' (recommended, semantic versioning), 'v1.1.1', 'v1.1', or '1.1'.
            Otherwise you can disable validation by running this command again with an extra '--no-validation' flag.
            Semantic versioning (semvar) identifiers are recommended.
            Take a look at https://en.wikipedia.org/wiki/Software_versioning#Semantic_versioning for a refresher."
        """
        )

    @property
    def i18n_path(self) -> Path:
        """The folder of the TS and QM files, in the plugin folder."""
        return Path(self.plugin_path) / self.i18n_folder

    def archive_name(self, release_version: str) -> str:
        """
        Returns the archive file name, next to the plugin sources, named after the plugin
        directory in the archive: the QGIS plugin manager installs it there, after the file name
        """
        # zipname: use dot before version number
        # and not dash since it's causing issues #22
        if "-" in self.plugin_zip_directory:
            logger.warning(DASH_WARNING)

        return str(
            Path(self.plugin_path).parent
            / f"{self.plugin_zip_directory}.{release_version}.zip"
        )

    def collect_metadata(self) -> Callable[[str, Any | None], Any]:
        """
        Returns a closure capturing a Dict of metadata, allowing to retrieve one
        value after the other while also iterating over the file once.

        As for configparser, a value continues on the lines indented deeper than
        its key. Unlike configparser, lines starting with '#' or ';' are kept in
        such a value, so that e.g. issue references in a changelog are not lost.
        """
        metadata_file = f"{self.plugin_path}/metadata.txt"
        metadata = {}
        key = None
        key_indent = 0
        with open(metadata_file) as fh:
            for line in fh:
                stripped = line.strip()
                indent = len(line) - len(line.lstrip())
                if key is not None and (not stripped or indent > key_indent):
                    # continuation of a multi-line value
                    metadata[key] += f"\n{stripped}"
                elif not stripped or stripped.startswith(("#", ";")):
                    # comment
                    continue
                elif "=" in stripped and not stripped.startswith("["):
                    key, value = stripped.split("=", 1)
                    key = key.strip()
                    metadata[key] = value.strip()
                    key_indent = indent
                else:
                    # section header
                    key = None
        metadata = {key: value.strip() for key, value in metadata.items()}

        def get_metadata(key: str, default_value: Any | None = None) -> Any:
            if not self.plugin_path:
                return ""

            value = metadata.get(key, None)
            if value:
                return value
            elif default_value is not None:
                return default_value
            else:
                logger.error(f"Mandatory key is missing in metadata: {key}")
                sys.exit(1)

        return get_metadata

    def __iter__(self) -> Iterator[tuple[str, Any]]:
        """Allows to represent attributes as dict, list, etc."""
        for k in vars(self):
            yield k, self.__getattribute__(k)

    def __str__(self) -> str:
        """Allows to represent instances as a string."""
        return str(dict(self))


# ############################################################################
# ####### Stand-alone run ########
# ################################
if __name__ == "__main__":
    pass
