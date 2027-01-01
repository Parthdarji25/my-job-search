"""Cleaning rules for text and links that people paste."""

import hashlib
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING = re.compile(
    r"^(utm_.*|gclid|fbclid|msclkid|mc_[a-z]+|igshid|ref|refid|trk|trackingid|gh_src|lever-source.*)$", re.I
)
COMPANY_SUFFIX = re.compile(r"\b(inc|llc|ltd|limited|pvt|private|gmbh|corp|corporation|plc|co)\b\.?")


def clean_url(value: str) -> str:
    """Return the link without tracking parameters. Raises ValueError unless it is a normal web link."""
    try:
        parts = urlsplit(value.strip())
        valid = parts.scheme in ("http", "https") and bool(parts.hostname) and not parts.username
        _ = parts.port
    except ValueError:
        valid = False
    if not valid or re.search(r"\s", value.strip()):
        raise ValueError("Enter a full web link that starts with https://")
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not TRACKING.match(k)]
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path, urlencode(query), parts.fragment))


def normalize(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.sub(r"[^\w+#]+", " ", text).split())


def normalize_company(value: str) -> str:
    plain = normalize(value)
    return " ".join(COMPANY_SUFFIX.sub(" ", plain).split()) or plain


def digest(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()
