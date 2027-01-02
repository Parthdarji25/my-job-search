"""Reads a stated pay range out of job text. Code does this, also when a model found the sentence."""

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

Period = Literal["year", "month", "day", "hour"]

# Longer signs first, so "US$" is not read as "$".
CURRENCIES = {
    "us$": "USD", "usd": "USD", "ca$": "CAD", "c$": "CAD", "cad": "CAD", "au$": "AUD", "a$": "AUD", "aud": "AUD",
    "s$": "SGD", "sgd": "SGD", "nz$": "NZD", "nzd": "NZD", "hk$": "HKD", "hkd": "HKD", "₹": "INR", "rs.": "INR",
    "rs": "INR", "inr": "INR", "€": "EUR", "eur": "EUR", "£": "GBP", "gbp": "GBP", "chf": "CHF", "pln": "PLN",
    "sek": "SEK", "nok": "NOK", "dkk": "DKK", "aed": "AED", "¥": "JPY", "jpy": "JPY", "$": "$",
}  # fmt: skip
SCALES = {
    "k": 1_000, "thousand": 1_000, "l": 100_000, "lpa": 100_000, "lac": 100_000, "lacs": 100_000, "lakh": 100_000,
    "lakhs": 100_000, "cr": 10_000_000, "crore": 10_000_000, "m": 1_000_000, "mn": 1_000_000, "million": 1_000_000,
}  # fmt: skip
LAKHS = {"lpa", "lac", "lacs", "lakh", "lakhs"}
CURRENCY = rf"(?:{'|'.join(re.escape(sign) for sign in CURRENCIES)})(?![a-z])"
AMOUNT = r"\d{1,3}(?:[.,]\d{2,3})+(?:[.,]\d{1,2})?|\d+(?:\.\d{1,2})?"
SCALE = rf"(?:{'|'.join(sorted(SCALES, key=len, reverse=True))})(?![a-z])"
ONE = rf"(?:{CURRENCY})?\s*(?:{AMOUNT})\s*(?:{SCALE})?\s*(?:{CURRENCY})?"
SPLIT = re.compile(
    rf"(?P<before>{CURRENCY})?\s*(?P<amount>{AMOUNT})\s*(?P<scale>{SCALE})?\s*(?P<after>{CURRENCY})?", re.I
)
PER = r"(?:\s*(?:per|an?|/)\s*(?:year|yr|annum|month|mo|day|hour|hr))?"
RANGE = re.compile(rf"(?<![\w.,])(?P<low>{ONE}){PER}\s*(?:-|–|—|to|and|bis)\s*(?P<high>{ONE})(?![\w]|[.,]\d)", re.I)
SINGLE = re.compile(rf"(?<![\w.,])(?P<only>{ONE})(?![\w]|[.,]\d)", re.I)

PERIODS: tuple[tuple[Period, re.Pattern[str]], ...] = (
    ("hour", re.compile(r"\b(per|an) hour\b|\bhourly\b|/\s?(hr|hour|h)\b", re.I)),
    ("day", re.compile(r"\b(per|a) day\b|\b(day|daily) rate\b|/\s?day\b", re.I)),
    ("month", re.compile(r"\b(per|a) month\b|\bmonthly\b|/\s?(mo|month)\b", re.I)),
    (
        "year",
        re.compile(
            r"\b(per|a) (year|annum)\b|\bannual(ly|i[sz]ed)?\b|\byearly\b|/\s?(yr|year)\b|\bp\.?a\b|\blpa\b|\bctc\b",
            re.I,
        ),
    ),
)
# Nobody earns this much in a month, so a range that starts here is a yearly one even when the text does not say so.
SURELY_YEARLY = 30_000
STRONG = {"USD", "CAD", "AUD", "SGD", "NZD", "EUR", "GBP", "CHF"}

US_STATES = (
    "AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|"
    "PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC"
)
# Whose dollar a bare "$" is, by the code or the place beside it.
DOLLARS = tuple(
    (code, re.compile(rf"(?<!\w)(?:{code}|{places})(?!\w)"))
    for code, places in (
        ("CAD", r"Canada|Canadian|CAN|Toronto|Vancouver|Montr[eé]al|Ottawa|Calgary|Ontario|Waterloo"),
        ("AUD", r"Australian?|Sydney|Melbourne|Brisbane|Perth"),
        ("SGD", r"Singapore"),
        ("NZD", r"New Zealand|Auckland|Wellington"),
        ("HKD", r"Hong Kong"),
        (
            "USD",
            r"United States|USA|US|U\.S\.(?:A\.)?|America|New York|NYC|San Francisco|SF|Bay Area|Seattle|Austin|Boston|"
            r"Denver|Chicago|Los Angeles|Atlanta|Miami|Dallas|Washington|California|Colorado|Texas|Palo Alto|"
            rf"Mountain View|San Jose|San Diego|Portland|Philadelphia|(?<=, )(?:{US_STATES})",
        ),
    )
)
PAY_WORDS = re.compile(r"\b(salary|salaries|compensation|pay|remuneration|ctc|gehalt|jahresgehalt|wage)\b", re.I)
NEAR = 160
# An amount of money, not a year or a phone number. Only India counts in lakhs, so that names the currency too.
MARKED = re.compile(rf"{CURRENCY}|(?<=\d)\s?(?:{'|'.join(sorted(LAKHS, key=len, reverse=True))})(?![a-z])", re.I)
# Pay that depends on results is not a salary.
NOT_SALARY = re.compile(r"\b(OTE|on[- ]target|commissions?|bonus|equity|incentives?)\b", re.I)


@dataclass(frozen=True)
class Pay:
    """A stated pay range. An end that the text leaves open is None."""

    low: Decimal | None
    high: Decimal | None
    currency: str
    period: Period | None


def _amount(digits: str) -> Decimal:
    """Read "196,000.00", "10,00,000", "60.000" and "127.5"."""
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", digits):
        return Decimal(digits.replace(".", ""))
    if re.fullmatch(r"\d{1,3}(\.\d{3})+,\d{1,2}", digits):
        return Decimal(digits.replace(".", "").replace(",", "."))
    return Decimal(digits.replace(",", ""))


def _currency(signs: set[str], sentence: str, location: str) -> str | None:
    """One clear currency, or None. A bare "$" counts only when the text or the place says whose dollar it is."""
    names = {CURRENCIES[sign.lower()] for sign in signs if sign}
    clear = names - {"$"}
    if len(clear) == 1:
        return clear.pop()
    if clear or not names:
        return None
    for text in (sentence, location):
        found = [currency for currency, pattern in DOLLARS if pattern.search(text)]
        if found:
            return found[0] if len(found) == 1 else None
    return None


def _period(sentence: str, lowest: Decimal, currency: str) -> Period | None:
    found = [period for period, pattern in PERIODS if pattern.search(sentence)]
    if len(found) == 1:
        return found[0]
    return "year" if not found and currency in STRONG and lowest >= SURELY_YEARLY else None


def _pay(ends: list[str], sentence: str, location: str) -> Pay | None:
    parts = [match for end in ends if (match := SPLIT.fullmatch(end.strip()))]
    if len(parts) != len(ends):
        return None
    signs = {sign for part in parts for sign in (part["before"], part["after"]) if sign}
    currency = _currency(signs, sentence, location)
    if not signs and any((part["scale"] or "").lower() in LAKHS for part in parts):
        currency = "INR"
    if currency is None:
        return None
    # In "18-24 LPA" and "120-150k" the size belongs to both numbers.
    last = (parts[-1]["scale"] or "").lower()
    amounts = []
    for part in parts:
        value, scale = _amount(part["amount"]), (part["scale"] or "").lower()
        if not scale and last and value < 1_000:
            scale = last
        amounts.append(value * SCALES.get(scale, 1))
    low, high = amounts[0], amounts[-1]
    if not 0 < low <= high:
        return None
    if len(amounts) == 1:
        if re.search(r"\b(up to|maximum|max\.?|bis( zu)?)\s*\S{0,4}$", sentence[: sentence.find(ends[0])], re.I):
            return Pay(None, high, currency, _period(sentence, high, currency))
        opened = re.search(
            r"\b(from|at least|starting at|minimum|ab)\s*\S{0,4}$", sentence[: sentence.find(ends[0])], re.I
        )
        if opened or re.match(r"\s*(\+|or more)", sentence[sentence.find(ends[0]) + len(ends[0]) :]):
            return Pay(low, None, currency, _period(sentence, low, currency))
    return Pay(low, high, currency, _period(sentence, low, currency))


def read_pay(sentence: str, location: str = "") -> Pay | None:
    """The pay that one sentence states, or None when it is not clear."""
    ranges = [[match["low"], match["high"]] for match in RANGE.finditer(sentence)]
    found = {pay for ends in ranges if (pay := _pay(ends, sentence, location))}
    if not ranges:
        singles = [match["only"] for match in SINGLE.finditer(sentence) if MARKED.search(match["only"])]
        found = {pay for end in singles if (pay := _pay([end], sentence, location))}
    return found.pop() if len(found) == 1 else None


def pay_in_text(text: str, location: str = "") -> Pay | None:
    """The one pay range that a whole job text states. Several ranges belong to several places, so none is taken."""
    found = set()
    for line in (" ".join(line.split()) for line in text.splitlines()):
        for match in RANGE.finditer(line):
            around = line[max(0, match.start() - NEAR) : match.end() + 40]
            if not PAY_WORDS.search(around) or "multiple ranges" in line.lower():
                continue
            if NOT_SALARY.search(line[max(0, match.start() - 45) : match.start()]):
                continue
            if not MARKED.search(match.group()):
                continue
            pay = _pay([match["low"], match["high"]], around, location)
            if pay is None:
                return None
            found.add((pay.low, pay.high, pay.currency, pay.period))
    return Pay(*found.pop()) if len(found) == 1 else None
