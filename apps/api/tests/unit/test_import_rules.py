"""Dependencies point one way. Each layer may import only the layers listed for it."""

import ast
import subprocess
import sys
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[2] / "app"
# region: allowed
ALLOWED = {
    "core": {"core"},
    "models": {"models", "core"},
    "schemas": {"schemas", "models", "core"},
    "repositories": {"repositories", "models", "core"},
    "ai": {"ai", "repositories", "models", "schemas", "core"},
    "sources": {"sources", "schemas", "core"},
    "agents": {"agents", "ai", "services", "schemas", "core"},
    "services": {"services", "repositories", "sources", "ai", "agents", "models", "schemas", "core"},
    "api": {"api", "services", "schemas", "models", "core"},
    "jobs": {"jobs", "main", "services", "ai", "sources", "models", "schemas", "core"},
}
# endregion: allowed
FORBIDDEN_LIBRARIES = {
    "services": {"fastapi", "starlette"},
    "repositories": {"fastapi", "starlette"},
    "agents": {"fastapi", "starlette", "sqlalchemy", "psycopg"},
}


def imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{path}: use absolute imports"
            found |= (
                {f"{node.module}.{alias.name}" for alias in node.names} if node.module == "app" else {node.module or ""}
            )
    return found


# region: each-layer
@pytest.mark.parametrize("layer", sorted(ALLOWED))
def test_layer_imports_only_what_it_may(layer: str) -> None:
    for path in (APP / layer).rglob("*.py"):
        for name in imports(path):
            root, _, rest = name.partition(".")
            if root == "app":
                assert rest.split(".")[0] in ALLOWED[layer], f"{path.relative_to(APP)} must not import {name}"
            else:
                assert root not in FORBIDDEN_LIBRARIES.get(layer, set()), (
                    f"{path.relative_to(APP)} must not import {name}"
                )


# endregion: each-layer


def test_the_app_starts_without_langgraph() -> None:
    """Loading it takes over a second of processor time, and the free server has a tenth of a processor."""
    code = "import sys, app.main; print({name.split('.')[0] for name in sys.modules} & {'langgraph', 'langchain_core'})"
    command = [sys.executable, "-c", code]
    ran = subprocess.run(command, capture_output=True, text=True, cwd=APP.parent, check=True)  # noqa: S603 - fixed text
    assert ran.stdout.strip() == "set()"


def test_every_layer_has_a_rule() -> None:
    assert {p.name for p in APP.iterdir() if p.is_dir() and p.name != "__pycache__"} == set(ALLOWED)
