import os
import shutil

from qgispluginci.parameters import Parameters


def can_skip_test_github():
    """Check when the GitHub test can run."""
    if os.getenv("CI") == "true":
        # On CI, always run the test when secrets are available (see test workflow)
        return os.getenv("HAS_SECRETS") != "true"

    return not os.getenv("github_token")


def can_skip_test_transifex():
    """Check when the Transifex test can run."""
    if os.getenv("CI") == "true":
        # On CI, always run the test when secrets are available (see test workflow)
        return os.getenv("HAS_SECRETS") != "true"

    return not os.getenv("tx_api_token")


def remove_translation_files(parameters: Parameters):
    """Remove the TS and QM files written in the plugin of the tests.

    They are pulled from Transifex or compiled by some tests, in the i18n folder, which is
    not in the repository: the next tests must not depend on them.
    """
    shutil.rmtree(parameters.i18n_path, ignore_errors=True)
