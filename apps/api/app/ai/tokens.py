"""Guesses tokens before a call. Providers count exactly, but only afterwards."""

import math


def count(text: str) -> int:
    """A careful guess. English has about 4 characters per token; Hindi and emoji use more bytes per token."""
    return math.ceil(max(len(text) / 3.6, len(text.encode()) / 4))


def fit(text: str, tokens: int) -> str:
    """Cut a text to about this many tokens, at the end of a line or word when one is near."""
    if count(text) <= tokens:
        return text
    size = max(0, int(len(text) * tokens / count(text)))
    while size and count(text[:size]) > tokens:
        size = int(size * 0.95)
    cut = text[:size]
    near = max(cut.rfind("\n"), cut.rfind(" "))
    return cut[:near].rstrip() if near > size * 0.8 else cut.rstrip()
