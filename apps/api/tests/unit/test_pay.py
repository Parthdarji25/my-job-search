"""Reading pay out of job text. A salary that is not clear stays "Not stated"."""

from decimal import Decimal

import pytest

from app.core.pay import Pay, pay_in_text, read_pay
from app.sources.base import JobIn


def pay(low: int | None, high: int | None, currency: str, period: str | None = "year") -> Pay:
    return Pay(Decimal(low) if low else None, Decimal(high) if high else None, currency, period)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("line", "location", "expected"),
    [
        ("The Austin, TX base pay range for this role is $196,000.00 - $294,000.00.", "", (196000, 294000, "USD")),
        ("Estimated annual salary is between €38,000 - €53,000", "Lisbon", (38000, 53000, "EUR")),
        ("For this role, the base salary range is between €120,000 -€140,000.", "", (120000, 140000, "EUR")),
        ("CAN base pay range per year: $173,000 - $233,000", "Remote", (173000, 233000, "CAD")),
        ("The expected salary range is $134,784 - $168,480.", "Toronto, Canada", (134784, 168480, "CAD")),
        ("Compensation: €127.5K – €201.6K", "Berlin", (127500, 201600, "EUR")),
        ("Salary: INR 18,00,000 to 24,00,000 per annum", "Pune", (1800000, 2400000, "INR")),
        ("Salary ₹18-24 LPA", "Pune", (1800000, 2400000, "INR")),
        ("CTC: 18 - 24 lakhs", "", (1800000, 2400000, "INR")),
        ("Gehalt: 60.000 – 80.000 € pro Jahr (annual salary)", "Köln", (60000, 80000, "EUR")),
        ("Pay: $34-$36/hour CAD", "Longueuil", (34, 36, "CAD", "hour")),
        ("Pay: £450 - £500 per day", "London", (450, 500, "GBP", "day")),
        ("Salary range: 9000 - 12000 PLN monthly", "Kraków", (9000, 12000, "PLN", "month")),
        ("Salary of USD 120k-150k", "", (120000, 150000, "USD")),
    ],
)  # fmt: skip
def test_a_clear_range_is_read(line: str, location: str, expected: tuple[object, ...]) -> None:
    found = pay(*expected)  # type: ignore[arg-type]
    assert read_pay(line, location) == found
    assert pay_in_text(f"About us\n{line}\nWe like tea.", location) == found


@pytest.mark.parametrize(
    "text",
    [
        "Salary is $165,000 - $193,000/yr in Denver and $193,000 - $227,000/yr in Boston",
        "Compensation: €127.5K – €201.6K • Multiple Ranges",
        "The expected OTE range, salary included, is $250,000 - $315,000.",
        "We manage $50M - $80M in assets.",
        "Salary: $120,000 - $150,000",
        "Salary: 120,000 - 150,000",
        "Salary range: €90,000 - €60,000",
        "We pay attention to detail. Call 2019 - 2021.",
        "Salary: competitive",
        "",
    ],
)
def test_an_unclear_salary_is_not_taken(text: str) -> None:
    assert pay_in_text(text) is None


def test_open_ranges_and_single_amounts() -> None:
    assert read_pay("We pay up to €80k a year") == pay(None, 80000, "EUR")
    assert read_pay("Salary from £45,000 a year") == pay(45000, None, "GBP")
    assert read_pay("£45,000+ per year") == pay(45000, None, "GBP")
    assert read_pay("The salary is £45,000 per annum") == pay(45000, 45000, "GBP")
    assert read_pay("The salary is good") is None


def test_an_amount_without_a_period_stays_without_one() -> None:
    assert read_pay("Pay for this position in the U.S. is $17.84 - $22.30") == Pay(
        Decimal("17.84"), Decimal("22.30"), "USD", None
    )
    assert read_pay("Salary ₹80,000 - ₹90,000") == pay(80000, 90000, "INR", None)


def test_a_listing_keeps_the_salary_its_source_gave() -> None:
    base = {"external_id": "1", "company": "Acme", "title": "Dev", "url": "https://x.example"}
    text = "Salary: €60,000 - €70,000 per year"
    given = JobIn(**base, text=text, salary_min=1, salary_max=2, salary_currency="USD").with_stated_pay()
    assert (given.salary_min, given.salary_currency) == (1, "USD")
    read = JobIn(**base, text=text).with_stated_pay()
    assert (read.salary_min, read.salary_max, read.salary_currency, read.salary_period) == (60000, 70000, "EUR", "year")
