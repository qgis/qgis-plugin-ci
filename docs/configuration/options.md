# Configuration

## Settings

The plugin must have a configuration, located at the top directory; it can be either:

- a YAML file named `.qgis-plugin-ci`
- an INI file named `setup.cfg` with a `[qgis-plugin-ci]` section
- a TOML file (= your actual `pyproject.toml` file) with a `[tool.qgis-plugin-ci]` section.

In the configuration, you should at least provide the following configuration:

- `plugin_path`, the folder where the source code is located under the git repository. See [Plugin source path](plugin_path).

You can find a template `.qgis-plugin-ci` in this repository.
You can read the docstring of the [Parameters module](../_apidoc/qgispluginci.parameters)
to know parameters which are available in the file.

## Conventions

QGIS-Plugin-CI is best served if you use these two conventions:

- [Semantic versioning](https://semver.org/)
- [Keep A Changelog](https://keepachangelog.com)

## Options

| Name | Required | Description | Example |
| :--- | :------: | :---------- | :------ |
| `create_date` | no | Plugin creation date. Used as `create_date` attribute in the custom `plugins.xml` repository. Defaults to build timestamp. | `1985-07-21` |
| `github_organization_slug` | no | The *organization* slug on SCM host (e.g. GitHub) and translation platform (e.g. Transifex). | `qgis` |
| `i18n_folder` | no | The folder of the TS and QM files, relative to `plugin_path`. Defaults to: `i18n`. | `resources/i18n` |
| `i18n_project` | no | The project on the translation platform (Transifex), which can be different from the one on the SCM host. Defaults to: `project_slug`. | `qgis-plugin-ci` |
| `i18n_resource_name` | no | The resource name, used for the TS files names (`<i18n_resource_name>_<lang>.ts`) and as the resource in Transifex. Defaults to: `project_slug`. | `qgis-plugin-ci` |
| `lrelease_path` | no | The path of the `lrelease` executable, used to compile TS files into QM files. Defaults to: `lrelease`. | `/usr/lib/qt6/bin/lrelease` |
| `plugin_path` | **yes** | The folder where the source code is located. Shouldn't have any dash character. Defaults to: `slugify(plugin_name)`. | qgis_plugin_CI_testing |
| `project_slug` | no | The *project* slug on SCM host (e.g. GitHub) and translation platform (e.g. Transifex). | `qgis-plugin-ci` |
| `pylupdate_path` | no | The path of the `pylupdate` executable, used to extract the strings to translate. Defaults to: `pylupdate6`. | `/usr/bin/pylupdate6` |
| `rcc_path` | no | The path of the `rcc` executable, used to compile `.qrc` resources files. Defaults to: `rcc`. | `/usr/lib/qt6/libexec/rcc` |
| `repository_plugin_id` | no | The plugin identifier in the repository where it is published or is intended to be published. | Typically the same `plugin_id` value than on the official repository, i.e. `"3951"`. Or using a DNS prefix: `plugins.myorg.com:99999` |
| `repository_plugin_url` | no | Base URL for the custom plugins repository. Equivalent to and can be overridden by the `-u`/`--plugin-repo-url` CLI option. Typically, the GitHub/GitLab Pages base URL of your project. | `https://qgis.github.io/qgis-plugin-ci/` for this project. `https://oslandia.gitlab.io/qgis/oslandia/` for this plugin hosted on public GitLab instance. |
| `repository_url_raw` | no | Base URL to the source code repository. | `https://raw.githubusercontent.com/qgis/qgis-plugin-ci` for a plugin hosted on Github; `https://gitlab.com/Oslandia/qgis/oslandia/-/raw/` for a plugin hosted on gitlab. |
| `timezone` | no | The timezone for the plugin creation date. Defaults to: `UTC`. | `Europe/Paris` |
| `skip_security_rules` | no | List of security rules to be skipped when uploading to plugins.qgis.org. | See [Skipping Security Rules](skip_security_rules.md)
| `transifex_organization` | no | The organization name in Transifex. Defaults to: `github_organization_slug`. | `qgis` |
| `translation_languages` | no | The languages the plugin is translated into. With `update-translation`, a TS file is created or updated for each language, the source language excluded, as well as the existing TS files. With `pull-translation`, the languages missing in Transifex are created. See [Translation](translation). Defaults to: an empty list. | `[fr, de]` |
| `translation_source_language` | no | The source language for translations. Defaults to: `en`. | `en` |

----

## Examples

### Using YAML file `.qgis-plugin-ci`

```yaml
plugin_path: qgis_plugin_ci_testing
github_organization_slug: qgis
project_slug: qgis-plugin-ci
```

### Using INI file `setup.cfg`

```ini
[qgis-plugin-ci]
plugin_path = QuickOSM
github_organization_slug = 3liz
project_slug = QuickOSM
```

### Using TOML file `pyproject.toml`

```toml
[tool.qgis-plugin-ci]
plugin_path = "qgis_plugin_ci_testing"
github_organization_slug = "qgis"
project_slug = "qgis-plugin-ci"
```
