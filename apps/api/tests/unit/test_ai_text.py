"""The small helpers around a model call: schemas, token guesses and removing contact details."""

from typing import Literal

import pytest
from pydantic import BaseModel, Field

from app.agents.guardrails.output import tidy
from app.ai.shapes import json_shape, read_json
from app.ai.tokens import count, fit
from app.core.redact import has_contact_details, put_back, redact, take_out


class Item(BaseModel):
    title: str = Field(max_length=20, description="A short name")
    kind: Literal["a", "b"]
    only: Literal["x"]


class Answer(BaseModel):
    items: list[Item] = Field(max_length=5)
    when: str | None = Field(default=None, pattern=r"\d+")


def test_schemas_are_in_the_strict_form() -> None:
    shape = json_shape(Answer)
    assert shape["required"] == ["items", "when"] and shape["additionalProperties"] is False
    assert shape["properties"]["when"] == {"anyOf": [{"type": "string"}, {"type": "null"}]}
    item = shape["$defs"]["Item"]
    assert item["required"] == ["title", "kind", "only"] and item["additionalProperties"] is False
    assert item["properties"]["title"] == {"description": "A short name", "type": "string"}
    assert item["properties"]["only"] == {"type": "string", "enum": ["x"]}


def test_a_free_dictionary_cannot_be_asked_for() -> None:
    class Loose(BaseModel):
        values: dict[str, str]

    with pytest.raises(TypeError, match="named fields"):
        json_shape(Loose)


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ('{"a": 1}', '{"a": 1}'),
        ('Sure!\n```json\n{"a": {}}\n``` Done', '{"a": {}}'),
        ("no", "no"),
        ("}{", "}{"),
        ("", ""),
    ],
)
def test_json_is_found_inside_other_text(text: str, found: str) -> None:
    assert read_json(text) == found


def test_token_guesses_are_careful() -> None:
    assert count("") == 0
    assert 230 <= count("word " * 200) <= 300
    assert count("नौकरी के लिए आवेदन") > count("Apply for a job") / 2


@pytest.mark.parametrize("text", ["word " * 1000, "x" * 5000, "नौकरी " * 900, "line\n" * 1000, "🙂" * 900])
def test_cut_texts_fit(text: str) -> None:
    for tokens in (0, 1, 50, 300):
        cut = fit(text, tokens)
        assert text.startswith(cut) and count(cut) <= tokens
    assert fit("short", 100) == "short"


@pytest.mark.parametrize(
    ("text", "clean"),
    [
        ("Write to asha.verma+jobs@example.co.in", "Write to [email]"),
        ("Call +91 98765 43210 or 098765-43210.", "Call [phone] or [phone]."),
        ("(022) 2345 6789 / +1 (415) 555-2671", "[phone] / [phone]"),
        ("linkedin.com/in/asha and https://asha.dev/cv?x=1", "[link] and [link]"),
        ("Asha Verma led it. ASHA VERMA", "[name] led it. [name]"),
        ("Confirm at evil.example/confirm today, or Evil.Com/now.", "Confirm at [link] today, or [link]."),
    ],
)
def test_contact_details_are_removed(text: str, clean: str) -> None:
    assert redact(text, ["Asha Verma", ""]) == clean
    assert not has_contact_details(clean)


@pytest.mark.parametrize(
    "text",
    [
        "2019 - 2023",
        "04.2019 - 06.2021",
        "on 12-01-2027 10:30",
        "2027-01-12 15:00 to 16:00",
        "₹24,00,000 a year",
        "2400000 INR",
        "1,200,000,000 events a day",
        "Python 3.13.1 at 10.20.30.40",
        "99.95% uptime over 12 months",
        "ISO 9001:2015",
        "Ashaland",
        "Node.js/Express, ASP.NET/C#, CI/CD and Socket.io/Redis",
        "B.Tech/M.Tech or B.E./B.Sc in CS, Ph.D/MSc",
        "St.Gallen/Basel, Sr.Engineer/Lead, e.g./i.e.",
    ],
)
def test_dates_numbers_and_versions_stay(text: str) -> None:
    assert redact(text, ["Asha"]) == text and not has_contact_details(text)


def test_a_name_that_is_also_a_word_goes_only_with_a_capital_letter() -> None:
    names = ["Will Smith", "Will", "Smith"]
    assert (
        redact("Will Smith will lead. WILL leads; will smith too.", names)
        == "[name] will lead. [name] leads; [name] too."
    )


@pytest.mark.parametrize(
    ("name", "text", "clean"),
    [
        ("Ann McDonald", "Dear Ms. McDonald, MCDONALD, mcdonald", "Dear Ms. [name], [name], mcdonald"),
        ("Rui DeSouza", "Dear DeSouza,", "Dear [name],"),
        ("Pat O'Brien", "Hi O'Brien, hi O\u2019Brien, hi OBrien", "Hi [name], hi [name], hi [name]"),
        ("Anna d'Angelo", "Ms. d'Angelo or D'Angelo", "Ms. [name] or [name]"),
        ("José Núñez-García", "Jose Nunez Garcia and JOSÉ", "[name] and [name]"),
        ("Nila Marrow", "Nila\n  Marrow", "[name]"),
        ("नीला मैरो", "प्रिय नीला,", "प्रिय [name],"),
    ],
)
def test_a_name_is_found_however_it_is_written(name: str, text: str, clean: str) -> None:
    assert redact(text, {name, *name.split()}) == clean


@pytest.mark.parametrize(
    ("text", "known", "stays"),
    [
        ("Confirm your place at evil.example today.", "", False),
        ("Confirm at evil.example/confirm.", "", False),
        ("I would like to work at Booking.com.", "Booking.com", True),
        ("I would like to work at Booking.com.", "Acorn", False),
        ("I know Node.js, ASP.NET and Socket.io.", "", True),
        ("I have a B.Com and a B.Tech degree, e.g. from Pune.", "", True),
    ],
)
def test_an_answer_leads_to_no_address(text: str, known: str, stays: bool) -> None:
    assert tidy(text, known=known) == (text if stays else "")


def test_details_return_to_their_place_after_a_change() -> None:
    """The AI sees "[link]". The saved resume must hold the real link again."""
    line = "Nila Marrow wrote https://x.example/a and https://y.example/b, mail nila@example.com"
    hidden, taken = take_out(line, ["Nila Marrow"])
    assert hidden == "[name] wrote [link] and [link], mail [email]"
    assert put_back(hidden, taken) == line
    assert put_back("Wrote [link] and then [link]", taken) == "Wrote https://x.example/a and then https://y.example/b"
    assert put_back("Call [phone]", taken) is None, "the line never had a phone number"
    assert put_back("No details", []) == "No details"
