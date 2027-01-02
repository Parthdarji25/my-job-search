"""A stand-in for every AI provider that answers by the kind of question."""

import json
from collections import defaultdict
from typing import Any

from app.ai.config import Model
from app.ai.providers.base import ProviderError, TextReply, TextRequest

Step = dict[str, Any] | str | ProviderError


class Answers:
    """Gives the prepared answers of each kind in turn, and repeats the last one. Remembers every question."""

    def __init__(self, **answers: Step | list[Step]) -> None:
        self.script: dict[str, list[Step]] = defaultdict(list)
        for shape, steps in answers.items():
            self.script[shape] = steps if isinstance(steps, list) else [steps]
        self.asked: list[tuple[str, TextRequest]] = []
        # Names of models that are down.
        self.broken: set[str] = set()

    async def complete(self, model: Model, request: TextRequest) -> TextReply:
        self.asked.append((model.name, request))
        if model.name in self.broken:
            raise ProviderError("busy")
        steps = self.script[request.shape_name]
        if not steps:
            raise ProviderError("refused")
        step = steps.pop(0) if len(steps) > 1 else steps[0]
        if isinstance(step, ProviderError):
            raise step
        return TextReply(step if isinstance(step, str) else json.dumps(step, ensure_ascii=False), 100, 50)

    def questions(self, shape: str) -> list[str]:
        return [request.user for _, request in self.asked if request.shape_name == shape]
