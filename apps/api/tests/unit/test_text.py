import pytest

from app.core.text import clean_url, normalize, normalize_company


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("https://Jobs.Example.com/1?utm_source=x&id=7&gclid=9", "https://jobs.example.com/1?id=7"),
        ("http://example.com/a?ref=mail#apply", "http://example.com/a#apply"),
        ("  https://example.com/a  ", "https://example.com/a"),
    ],
)
def test_tracking_is_removed_and_the_rest_kept(given: str, expected: str) -> None:
    assert clean_url(given) == expected


@pytest.mark.parametrize(
    "given",
    [
        "javascript:alert(1)",
        "data:text/html,x",
        "ftp://example.com",
        "example.com",
        "https://",
        "https://a b.com",
        "https://user@example.com",
        "https://example.com:bad/",
        "http://[bad",
    ],
)
def test_unsafe_or_broken_links_are_refused(given: str) -> None:
    with pytest.raises(ValueError, match="https://"):
        clean_url(given)


def test_company_names_match_without_legal_suffixes() -> None:
    assert normalize_company("Northwind Pvt. Ltd.") == normalize_company("NORTHWIND")
    assert normalize_company("Co") == "co"
    assert normalize("C++ / C# Developer") == "c++ c# developer"
