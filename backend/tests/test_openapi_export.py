"""docs/openapi.json must match the API. If this fails, regenerate it:

    cd backend
    python -m scripts.export_openapi
"""

from scripts.export_openapi import OPENAPI_PATH, render


def test_committed_openapi_file_is_up_to_date():
    assert OPENAPI_PATH.exists(), "docs/openapi.json is missing: run python -m scripts.export_openapi"
    assert OPENAPI_PATH.read_text(encoding="utf-8") == render()