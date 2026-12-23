# Translating your plugin

The plugin can be translated on [Weblate](https://weblate.org/) or [Transifex](https://www.transifex.com/).
The translation platform depends on the token given to the command: `--weblate-token` or `--transifex-token`.

## Configuration

| Option | Description | Default |
| :----- | :---------- | :------ |
| `translation_source_language` | The language of the strings in the plugin source code. | `en` |
| `translation_languages` | The languages to translate the plugin into. | |
| `i18n_resource_name` | The name of the TS and QM files (`<i18n_resource_name>_<lang>.ts`, in the `i18n` folder of the plugin).<br/>It is also the resource on Transifex. | `project_slug` |
| `i18n_project` | The project on the translation platform, Weblate or Transifex.<br/>On Weblate, `<project>/<component>`, like [wlc](https://docs.weblate.org/en/latest/wlc.html). Without a component, the component has the same slug as the project. | `project_slug` |
| `weblate_url` | The Weblate API URL, for a self-hosted Weblate. | `https://hosted.weblate.org/api/` |
| `transifex_organization` | The organization on Transifex. | `github_organization_slug` |

## Local TS files

Without any online translation platform, the TS files can be kept in the `i18n` folder of the plugin,
named `<i18n_resource_name>_<lang>.ts`, one for each language in `translation_languages`.
The folder can be changed with `i18n_folder`, relative to `plugin_path`.

```yaml
i18n_folder: i18n  # default
translation_source_language: en  # default
translation_languages:
  - fr
  - de
```

`update-translation` creates or updates the TS file of the source language and of each language
in `translation_languages`, the source language excluded. The existing TS files of the resource
in the `i18n` folder are updated too, even if their language is not in `translation_languages`,
like `pull-translation` does with the languages available in Transifex. It also sets the `language` and
`sourcelanguage` attributes of the TS files, needed by Qt Linguist.

The strings removed from the plugin are dropped from the TS file of the source language, but kept
with their translation, as obsolete, in the TS files of the other languages. They can be reused in
Qt Linguist when a string is slightly changed or restored, and they are not compiled into the QM files.

## Weblate

Weblate support is optional. Install it with:

```bash
pip install 'qgis-plugin-ci[weblate]'
```

This also installs PyQt, which provides `pylupdate`, used to extract the strings to translate.
If needed, set its path with `pylupdate_path` in the configuration.

### Setting up Weblate

qgis-plugin-ci does not create anything on Weblate. Before the first push, create on Weblate:

- the project and the component, matching `i18n_project` (`<project>/<component>`)
- the component uses the *Qt Linguist translation file* (TS) format
  and the file mask `<path to the plugin>/i18n/<i18n_resource_name>_*.ts`
- the languages listed in `translation_languages`

A language of `translation_languages` missing on Weblate is skipped with a warning when pulling the translations.

The API token is either a personal token (`wlu_...`, in your Weblate profile) or a project token.
It needs the permission to upload the source strings to push them.

### Push and pull

```bash
# extract the strings from the plugin and push the source TS file to Weblate
qgis-plugin-ci push-translation --weblate-token ${WEBLATE_TOKEN}

# pull the TS files of all the languages from Weblate, and compile them into QM files
qgis-plugin-ci pull-translation --weblate-token ${WEBLATE_TOKEN} --compile
```

Only the source strings are updated by `push-translation`, the translations made on Weblate are left untouched.

When releasing or packaging with `--weblate-token`, the translations are pulled, compiled and added to the plugin archive:

## Transifex

Transifex support is optional. Install it with:

```bash
pip install 'qgis-plugin-ci[transifex]'
```

This also installs PyQt, which provides `pylupdate`, used to extract the strings to translate.
If needed, set its path with `pylupdate_path` in the configuration.

The project and the resource are created on Transifex on the first push if they do not exist.
With `pull-translation`, the languages of `translation_languages` missing in Transifex are created,
then the TS files of all the languages available in Transifex are downloaded.

For instance, to push translations to Transifex, this GitHub Action can be used :

```yaml
name: Transifex

on:
  push:
    paths:
      - '**.py'
      - '**.ui'

jobs:
  push:
    name: Push to Transifex
    runs-on: ubuntu-latest
    if: github.repository == 'ORGANIZATION/REPOSITORY'

    steps:
    - uses: actions/checkout@v6

    - name: Set up Python
      uses: actions/setup-python@v6
      with:
        python-version: "3.15"

    - name: Install Python requirements
      run: pip install qgis-plugin-ci[transifex]

    - name: Push to Transifex
      run: qgis-plugin-ci push-translation --transifex-token ${{ secrets.TRANSIFEX_TOKEN }}
```
