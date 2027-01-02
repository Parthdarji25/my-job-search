"""No model learns who the person is. Here the account and the resume even have different names."""

from typing import Any

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.providers.fake import FakeVectors
from tests.ai import Answers
from tests.conftest import SignIn
from tests.integration.conftest import RunAgent, UseAI, add_resume
from tests.integration.test_agent_assistant import ROUTE
from tests.integration.test_agent_email import INVITATION, READING, person
from tests.integration.test_applications import add as track
from tests.integration.test_interviews import add_round, ask
from tests.integration.test_vectors import embedder_of

NAMES = ("Asha", "Verma", "Nila", "Marrow")
# Only the questions matter here, so these get an answer that nobody can use.
SHAPES = (
    "EmailReading", "SpokenAnswer", "TopicName", "FollowUps", "InterviewPack", "MatchNotes", "ResumeEdits", "JobFacts",
)  # fmt: skip


async def test_no_question_to_a_model_names_the_person(
    sign_in: SignIn,
    use_ai: UseAI,
    run_agent: RunAgent,
    app: FastAPI,
    sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    answers: dict[str, Any] = dict.fromkeys(SHAPES, "no")
    groq = Answers(Route=ROUTE, TrackerAnswer={"text": "You have 1 application.", "rows": [1]}, **answers)
    vectors = FakeVectors(1024)
    app.state.embedder = embedder_of(sessionmaker, vectors)
    use_ai(groq=groq)
    client = await sign_in(name="Asha Verma")
    resume = await add_resume(client)
    assert resume["data"]["contact"]["name"] == "Nila Marrow"
    await client.patch("/api/profile", json={"headline": "Asha, a backend developer", "skills": ["Python"]})
    text = "Nila Marrow, this job at Northwind is for you, Asha! You will build APIs in Python with FastAPI."
    mine = await track(client, company="Northwind", description=text, stage="applied")
    first = await add_round(client, mine["id"])
    [question] = await ask(client, first["id"], "Nila, how does an index in a database work?")
    await client.patch(f"/api/questions/{question['id']}", json={"my_answer": "I said that Asha Verma likes them."})

    await run_agent(client, "email", text=INVITATION)
    for action in ("answer", "topic", "follow_ups"):
        await run_agent(client, "interview", action=action, question_id=question["id"])
    await run_agent(client, "interview", action="pack", application_id=mine["id"])
    await run_agent(
        client,
        "assistant",
        text="I am Nila. Where did I apply?",
        history=[{"role": "person", "text": "My name is Asha Verma."}, {"role": "assistant", "text": "Hello Asha."}],
    )
    await run_agent(client, "match", application_id=mine["id"])
    await run_agent(client, "tailor", application_id=mine["id"], parts=["resume"])
    await client.post("/api/job-text", json={"text": f"Dear Asha Verma, please apply. {text}"})

    asked = {request.shape_name: request.user for _, request in groq.asked}
    assert set(asked) == {*SHAPES, "Route", "TrackerAnswer"}
    # The text of a tracked job belongs to the listing, so it stays as it is for the agents that read listings.
    listings = {"InterviewPack", "MatchNotes", "ResumeEdits"}
    for shape, user in asked.items():
        own = user.replace(text, "") if shape in listings else user
        assert not [name for name in NAMES if name in own], shape
    assert vectors.asked and not [name for name in NAMES if name in " ".join(vectors.asked)]


async def test_a_quote_is_compared_with_the_text_that_the_model_saw(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    """The model reads "[name]" and no hidden characters. Its quote must still count as the words of the email."""
    hello = "Hi Nila, we would love to meet you for an interview."
    reading: dict[str, Any] = {**READING, "proof": hello.replace("Nila", "[name]"), "task": None}
    use_ai(groq=Answers(EmailReading=reading))
    client = await person(sign_in)
    await add_resume(client)
    await track(client, company="Acorn", stage="applied")
    email = INVITATION.replace(
        "We would like to invite you", f"{hello[:12]}\u200b{hello[12:]} We would like to invite you"
    )
    suggestion = (await run_agent(client, "email", text=email))["proposal"]["suggestion"]
    assert suggestion["stage"] == "interview" and suggestion["proof"] == reading["proof"]
