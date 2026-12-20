"""Write the API description (OpenAPI) to docs/openapi.json.

Run from the backend/ folder:  python -m scripts.export_openapi

The frontend tests compare their TypeScript types with that file, so run this
again (and commit the result) whenever an endpoint or a schema changes.
"""

import json
from pathlib import Path

from app.main import app

OPENAPI_PATH = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"


def render() -> str:
    """The OpenAPI document as stable, readable JSON text."""
    return json.dumps(app.openapi(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> None:
    OPENAPI_PATH.parent.mkdir(parents=True, exist_ok=True)
    OPENAPI_PATH.write_text(render(), encoding="utf-8")
    print(f"Wrote {OPENAPI_PATH}")


if __name__ == "__main__":
    main()