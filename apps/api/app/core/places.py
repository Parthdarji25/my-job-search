"""Different names for the same place, and the large cities of a country that listings often leave out."""

import re

SAME = (
    ("bengaluru", "bangalore"),
    ("mumbai", "bombay", "navi mumbai"),
    ("gurugram", "gurgaon"),
    ("delhi", "new delhi", "delhi ncr", "ncr"),
    ("chennai", "madras"),
    ("kolkata", "calcutta"),
    ("pune", "poona"),
    ("thiruvananthapuram", "trivandrum"),
    ("kochi", "cochin"),
    ("munich", "münchen"),
    ("cologne", "köln"),
    ("united states", "usa", "us", "u.s."),
    ("united kingdom", "uk", "u.k.", "england"),
    ("germany", "deutschland"),
)
CITIES = {
    "india": (
        "bengaluru bangalore mumbai pune hyderabad chennai delhi gurugram gurgaon noida kolkata ahmedabad jaipur kochi "
        "indore chandigarh coimbatore thiruvananthapuram nagpur bhubaneswar mysuru mysore"
    ).split(),
    "germany": "berlin munich münchen hamburg frankfurt köln cologne stuttgart düsseldorf leipzig".split(),
    "united kingdom": "london manchester edinburgh bristol cambridge".split(),
}


def one_name(location: str) -> str:
    """The location with one fixed name for each place that has several, for comparing two listings."""
    text = location.casefold()
    for main, *others in SAME:
        for other in sorted(others, key=len, reverse=True):
            text = re.sub(rf"(?<!\w){re.escape(other)}(?!\w)", main, text)
    return text


def place_names(place: str) -> list[str]:
    """The place itself, its other names, and for some countries their large cities."""
    wanted = " ".join(place.casefold().split())
    names = [wanted, *next((group for group in SAME if wanted in group), ())]
    for country, cities in CITIES.items():
        if country in names:
            names += cities
    return list(dict.fromkeys(names))


def place_pattern(place: str) -> str:
    """A pattern for whole words that both Postgres and Python understand."""
    return rf"(^|\W)({'|'.join(re.escape(name) for name in place_names(place))})($|\W)"


def in_place(location: str, place: str) -> bool:
    return bool(re.search(place_pattern(place), location.casefold()))
