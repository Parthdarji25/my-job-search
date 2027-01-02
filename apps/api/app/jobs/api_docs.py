"""Write docs/api.md and the OpenAPI file the web client is generated from: python -m app.jobs.api_docs [--check]"""

import json
import sys
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.main import create_app

ROOT = Path(__file__).resolve().parents[4]
INTRO = """# API

This page lists every address of the API. The program `app.jobs.api_docs` writes it from the code.

```mermaid
flowchart LR
  B[Browser]:::web -->|cookie| A["/api/..."]:::api
  A -->|2xx| D[Data]:::data
  A -->|4xx or 5xx| E[One error shape]:::api
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
```

The diagram shows that every failure looks the same:
`{"error": {"code", "message", "fields", "request_id"}}`.

- Everything except sign-in, health and the calendar link needs the session cookie. Without it the answer is 401.
- Another user's record answers 404.
- Changes must come from the JobPilot website, checked by the `Origin` header.
- Lists return `items` and `next_cursor`. Send `cursor` to get the next page.
- Creating an application accepts an `Idempotency-Key` header, so a retry does not create a second one.
"""


def build() -> dict[Path, str]:
    spec: dict[str, Any] = create_app(Settings(env="test")).openapi()
    groups: dict[str, list[str]] = {}
    for path, methods in spec["paths"].items():
        for method, operation in methods.items():
            tag = operation.get("tags", ["other"])[0]
            summary = (operation.get("description") or operation["summary"]).split("\n")[0]
            groups.setdefault(tag, []).append(f"| `{method.upper()}` | `{path}` | {summary} |")
    sections = [
        f"\n## {tag.capitalize()}\n\n| Method | Address | What it does |\n|---|---|---|\n" + "\n".join(rows) + "\n"
        for tag, rows in groups.items()
    ]
    return {
        ROOT / "docs/api.md": INTRO + "".join(sections),
        ROOT / "apps/web/openapi.json": json.dumps(spec, indent=1, sort_keys=True) + "\n",
    }


def main() -> int:
    stale = []
    for path, text in build().items():
        if "--check" in sys.argv:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(path.name)
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
    if stale:
        print(f"Out of date: {', '.join(stale)}. Run: python -m app.jobs.api_docs")
    return bool(stale)


if __name__ == "__main__":
    raise SystemExit(main())
