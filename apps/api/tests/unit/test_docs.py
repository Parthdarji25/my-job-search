import ast
from pathlib import Path

from app.jobs.api_docs import build

ROOT = Path(__file__).resolve().parents[4]


def test_api_page_and_client_description_match_the_code() -> None:
    for path, text in build().items():
        assert path.read_text(encoding="utf-8") == text, f"{path.name}: run python -m app.jobs.api_docs"


def test_every_service_method_is_documented() -> None:
    guide = (ROOT / "docs/services.md").read_text(encoding="utf-8")
    sections = {part.split("\n", 1)[0].strip(): part for part in guide.split("\n## ")[1:]}
    for path in (ROOT / "apps/api/app/services").glob("*.py"):
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if not isinstance(node, ast.ClassDef) or not node.name.endswith("Service"):
                continue
            assert node.name in sections, f"{node.name} has no section in docs/services.md"
            methods = {
                item.name: item
                for item in node.body
                if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef) and not item.name.startswith("_")
            }
            for name, item in methods.items():
                assert ast.get_docstring(item), f"{node.name}.{name} needs a docstring"
                assert f"`{name}`" in sections[node.name], f"{node.name}.{name} is missing from docs/services.md"
            listed = {row.split("`")[1] for row in sections[node.name].splitlines() if row.startswith("| `")}
            assert listed == set(methods), f"{node.name}: docs list methods that do not exist"
