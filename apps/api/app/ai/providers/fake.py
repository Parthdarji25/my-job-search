"""Stands in for every provider in tests and in browser runs. It uses no network."""

import hashlib
import json
import math
import random
import re
from pathlib import Path
from typing import Any

from app.ai.config import Model
from app.ai.providers.base import ProviderError, TextReply, TextRequest, VectorReply
from app.ai.tokens import count


class FakeText:
    """Answers from a folder: one file per kind of answer, each with a list of cases.

    A case is `{"when": ["words"], "answer": {...}}` or `{"when": [...], "problem": "busy"}`. The first case whose
    words all occur in the question is used.
    """

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.asked: list[TextRequest] = []

    async def complete(self, model: Model, request: TextRequest) -> TextReply:
        """Return the prepared answer. Raises ProviderError when the case says so, or when there is none."""
        self.asked.append(request)
        path = self.folder / f"{request.shape_name}.json"
        cases: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        for case in cases:
            if all(words in request.user for words in case.get("when", [])):
                if problem := case.get("problem"):
                    raise ProviderError(problem)
                text = json.dumps(case["answer"], ensure_ascii=False)
                return TextReply(text, count(request.system + request.user), count(text))
        raise ProviderError("refused")


class FakeVectors:
    """Vectors from words: texts that share words point in a similar direction, like real ones do."""

    def __init__(self, dimensions: int) -> None:
        self.dimensions = dimensions
        self.asked: list[str] = []

    async def embed(self, model: Model, texts: list[str]) -> VectorReply:
        """Return one vector of length 1 per text."""
        self.asked += texts
        return VectorReply([self._vector(text) for text in texts], sum(count(text) for text in texts))

    def _vector(self, text: str) -> list[float]:
        total = [0.0] * self.dimensions
        for word in set(re.findall(r"\w+", text.lower())):
            seed = int.from_bytes(hashlib.sha256(word.encode()).digest()[:8])
            numbers = random.Random(seed)  # noqa: S311 - the same word must always give the same direction
            total = [value + numbers.gauss(0, 1) for value in total]
        length = math.sqrt(sum(value * value for value in total)) or 1.0
        return [value / length for value in total]
