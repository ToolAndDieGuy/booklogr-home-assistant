#!/usr/bin/env bash
# Runs the pytest tests inside Home Assistant's own image, which has the library versions that belong together.
# A plain "pip install" picks newer ones that the test helpers don't fit.
#   bash tests/unit.sh [more options for docker run]
set -euo pipefail
cd "$(dirname "$0")/.."
docker run --rm -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD:/work:ro" -w /work "$@" --entrypoint sh "homeassistant/home-assistant:${HOME_ASSISTANT:-2026.12.4}" -ec '
    python -m venv --system-site-packages /tmp/tests
    /tmp/tests/bin/pip install -q pytest-homeassistant-custom-component
    /tmp/tests/bin/python -m pytest -q -p no:cacheprovider'
