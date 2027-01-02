"""What a run may use. The server makes it for each run, and it is never stored with the state."""

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from app.agents.prompts import load_prompt
from app.ai.config import Privacy, Task
from app.ai.router import AIProvider, Budget, Prompt
from app.services.bundle import OpenServices

MAX_STEPS = 6
MAX_CALLS = 5
MAX_SECONDS = 90.0
# What the two tags around a text need.
TAGS = 40


@dataclass(frozen=True)
class RunContext:
    """One run of one person. `user_id` comes from the session, so no model can choose whose data a tool reads."""

    run_id: uuid.UUID
    user_id: uuid.UUID
    ai: AIProvider
    budget: Budget
    services: OpenServices
    on_step: Callable[[int, str], Awaitable[None]]
    on_answer: Callable[[str, str, bool], Awaitable[None]]

    async def ask[T: BaseModel](self, task: Task, prompt: str, text: str, answer: type[T]) -> T:
        """Ask for a task with a prompt file. Everything an agent sends is treated as personal data."""
        file = load_prompt(prompt)
        question = Prompt(task, file.version, file.system, text, Privacy.PERSONAL)
        found = await self.ai.ask(question, answer, user_id=self.user_id, budget=self.budget)
        await self.on_answer(file.version, found.model, found.weaker)
        return found.value

    def room(self, task: Task, prompt: str, answer: type[BaseModel]) -> int:
        """How many tokens of data fit into one question."""
        return self.ai.room(task, load_prompt(prompt).system, answer)


Update = dict[str, Any]
