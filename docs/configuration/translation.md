# Using Transifex to translate your plugin

Transifex support is optional. Install it with:

```bash
pip install 'qgis-plugin-ci[transifex]'
```

This also installs PyQt, which provides `pylupdate`, used to extract the strings to translate.
If needed, set its path with `pylupdate_path` in the configuration.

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
