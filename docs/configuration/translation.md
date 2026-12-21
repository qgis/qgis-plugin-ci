# Translating your plugin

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

```bash
# extract the strings from the plugin into the TS files, and compile them into QM files
qgis-plugin-ci update-translation --compile
```

The TS files can then be translated with Qt Linguist.

When packaging or releasing, `--compile-all-ts` compiles the TS files and adds the QM files to the plugin archive:

```bash
qgis-plugin-ci package 1.0.0 --compile-all-ts
```

## Transifex

Transifex support is optional. Install it with:

```bash
pip install 'qgis-plugin-ci[transifex]'
```

This also installs PyQt, which provides `pylupdate`, used to extract the strings to translate.
If needed, set its path with `pylupdate_path` in the configuration.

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
      run: qgis-plugin-ci push-translation ${{ secrets.TRANSIFEX_TOKEN }}
```
