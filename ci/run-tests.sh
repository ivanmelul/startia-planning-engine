# Run by .github/workflows/tests.yml on every pull request to main, as `sh ci/run-tests.sh`.
# Written by `ingol init --test-command`. A failing command fails the step. This file
# changes through a pull request that needs approval.
set -eu
python -m pip install --quiet pytest
python -m pytest
