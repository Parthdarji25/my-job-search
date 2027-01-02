import ast
import re
from pathlib import Path

from app.jobs.api_docs import build
from app.models import Base

ROOT = Path(__file__).resolve().parents[4]


def test_api_page_and_client_description_match_the_code() -> None:
    for path, text in build().items():
        assert path.read_text(encoding="utf-8") == text, f"{path.name}: run python -m app.jobs.api_docs"


def test_every_test_named_in_the_edge_cases_exists() -> None:
    page = (ROOT / "docs/edge-cases.md").read_text(encoding="utf-8")
    files = {path.name: path.read_text(encoding="utf-8") for path in (ROOT / "apps/api/tests").rglob("test_*.py")}
    for file, test in re.findall(r"`(test_\w+\.py)(?:::(test_\w+))?`", page):
        assert file in files and f"def {test}" in files[file], f"{file}::{test}"
    for test in re.findall(r"`(test_\w+)`", page):
        assert any(f"def {test}(" in text for text in files.values()), test
    # Browser tests, web tests and the backup test are named by the first words of their title.
    for file, title in re.findall(r"`([\w./-]+\.(?:spec|test)\.\w+): ([^`]+)`", page):
        text = (ROOT / file).read_text(encoding="utf-8")
        assert re.search(rf'\b(?:test|it)\("{re.escape(title)}', text), f"{file}: {title}"


def test_the_deployment_page_explains_every_setting() -> None:
    page = (ROOT / "docs/deployment.md").read_text(encoding="utf-8")
    table = page.split("## Every setting")[1].split("\n## ")[0]
    rows = [row.split("|")[1] for row in table.splitlines() if row.startswith("| `")]
    explained = {name for row in rows for name in re.findall(r"`(\w+)`", row)}
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    used = set(re.findall(r"^(\w+)=", example, re.M))
    for workflow in (ROOT / ".github/workflows").glob("*.yml"):
        used |= set(re.findall(r"\b(?:secrets|vars)\.(\w+)", workflow.read_text(encoding="utf-8")))
    used |= set(re.findall(r"- key: (\w+)", (ROOT / "render.yaml").read_text(encoding="utf-8")))
    assert explained == used


def test_the_database_diagrams_match_the_tables() -> None:
    page = (ROOT / "docs/architecture.md").read_text(encoding="utf-8")
    tables = Base.metadata.tables
    for name in tables:
        assert re.search(rf"\b{name}\b", page), f"{name} is not on the page"
    lines = [line for diagram in re.findall(r"erDiagram\n(.*?)```", page, re.S) for line in diagram.splitlines()]
    for parent, ends, child in (line.split()[:3] for line in lines):
        if child == "checkpoints":  # LangGraph makes this table.
            continue
        column = next(key.parent for key in tables[child].foreign_keys if key.column.table.name == parent)
        only_one = column.unique or list(tables[child].primary_key) == [column]
        assert ends[:2] == ("|o" if column.nullable else "||"), f"{child} may or must have one of {parent}"
        assert ends.endswith("|" if only_one else "{"), f"{parent} has one or many of {child}"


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
