"""The agent that prepares interviews. Code decides which questions are recorded ones, and checks every example."""

from typing import Any

from app.ai.providers.base import ProviderError
from tests.ai import Answers
from tests.conftest import SignIn
from tests.integration.conftest import RunAgent, UseAI, add_resume
from tests.integration.test_applications import add as track
from tests.integration.test_interviews import add_round, ask

JOB = "You will build APIs in Python and FastAPI and run them with Docker. You know PostgreSQL well."
OUTLINE = {
    "situation": {"text": "Copper Finch Labs needed a billing service.", "sources": ["L2", "L3"]},
    "task": {"text": "It had to answer 2 million requests a day.", "sources": ["L3"]},
    "action": {"text": "You built it in Python and FastAPI.", "sources": ["L3"]},
    "result": {"text": "Hosting cost 30% less with Docker.", "sources": ["L4"]},
}


def item(question: str, asked_id: str | None = None, outline: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"question": question, "asked_id": asked_id, "why": "The job names it.", "outline": outline}


async def test_a_pack_labels_recorded_questions_in_code(sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent) -> None:
    invented = {**OUTLINE, "result": {"text": "You led 12 engineers and won an award.", "sources": ["L3"]}}
    groq = Answers(
        InterviewPack={
            "questions": [
                item("What is an index in a database?", "Q1"),
                item("How does a Python generator work?", "Q9"),
                item("Tell me about a service you built.", None, OUTLINE),
                item("Tell me about a team you led.", None, invented),
                item("how does a python generator WORK"),
            ],
            "not_enough": None,
        }
    )
    use_ai(groq=groq)
    client = await sign_in()
    await add_resume(client)
    mine = await track(client, company="Northwind", description=JOB)
    first = await add_round(client, mine["id"], kind="technical", mode="video", starts_at="2026-12-01T10:00:00Z")
    await ask(client, first["id"], "Explain how a database index works")
    other = await track(client, company="Birch", description=JOB)
    await ask(client, (await add_round(client, other["id"]))["id"], "Why do you want to work at Birch?")
    run = await run_agent(client, "interview", action="pack", application_id=mine["id"])
    assert (run["status"], run["proposal"], run["steps"]) == ("succeeded", None, 3)
    items = run["result"]["items"]
    assert [(entry["asked"], entry["question"]) for entry in items] == [
        (True, "Explain how a database index works"),
        (False, "How does a Python generator work?"),
        (False, "Tell me about a service you built."),
        (False, "Tell me about a team you led."),
    ]
    assert [part["part"] for part in items[2]["outline"]] == ["situation", "task", "action", "result"]
    assert items[2]["outline"][3]["proof"] == ["Cut the cost of hosting by 30% with Docker."]
    assert items[3]["outline"] == [], "the resume names no team and no award"
    [question] = groq.questions("InterviewPack")
    assert "Explain how a database index works" in question and "Why do you want to work at Birch" not in question
    assert "technical round, video, 2026-12-01, pending" in question
    assert "Marrow" not in question and "nila@" not in question


async def test_a_weak_answer_comes_back_although_there_are_many_questions(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    groq = Answers(InterviewPack={"questions": [item("How do joins work?", "Q1")], "not_enough": None})
    use_ai(groq=groq)
    client = await sign_in()
    mine = await track(client, description=JOB)
    asked = await ask(
        client, (await add_round(client, mine["id"]))["id"], *(f"Question {number}?" for number in range(40))
    )
    await client.patch(f"/api/questions/{asked[7]['id']}", json={"outcome": "poor"})
    run = await run_agent(client, "interview", action="pack", application_id=mine["id"])
    assert (run["result"]["items"][0]["asked"], run["result"]["items"][0]["question"]) == (True, "Question 7?")


async def test_a_pack_works_without_a_resume_or_a_description(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    use_ai(groq=Answers(InterviewPack={"questions": [item("Why this role?", None, OUTLINE)], "not_enough": None}))
    client = await sign_in()
    mine = await track(client, title="Chef")
    result = (await run_agent(client, "interview", action="pack", application_id=mine["id"]))["result"]
    assert result["items"] == [
        {"asked": False, "question": "Why this role?", "why": "The job names it.", "outline": []}
    ]
    assert result["notices"] == [
        "This application has no job description, so the questions rest on its title and on your records.",
        "Add a resume in Latin letters to get outlines for your answers.",
    ]


async def test_a_better_answer_uses_only_the_resume_and_own_words(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    use_ai(
        groq=Answers(
            SpokenAnswer={
                "sentences": [
                    {"text": "An index is a sorted copy of some columns.", "sources": ["answer"]},
                    {"text": "I used one when I moved 14 reports to PostgreSQL.", "sources": ["L6"]},
                    {"text": "That made my queries 80% faster.", "sources": ["L6"]},
                    {"text": "I added it on the customer number.", "sources": ["answer"]},
                ],
                "not_enough": None,
            }
        )
    )
    client = await sign_in()
    await add_resume(client)
    mine = await track(client, description=JOB)
    [question] = await ask(client, (await add_round(client, mine["id"]))["id"], "How does an index work?")
    url = f"/api/questions/{question['id']}"
    await client.patch(url, json={"my_answer": "I said it is a sorted copy, and that I added one on customer number"})
    run = await run_agent(client, "interview", action="answer", question_id=question["id"])
    suggestion = run["proposal"]["suggestion"]
    assert (run["status"], suggestion["kind"]) == ("waiting", "better_answer")
    assert suggestion["text"] == (
        "An index is a sorted copy of some columns. I used one when I moved 14 reports to PostgreSQL. "
        "I added it on the customer number."
    )
    assert suggestion["sentences"][1]["proof"] == ["Moved 14 reports from spreadsheets to PostgreSQL. Call [email]"], (
        "a proof is shown as the AI saw it"
    )
    assert suggestion["removed"] == [{"text": "That made my queries 80% faster.", "reasons": ["80%", "“faster”"]}]
    stored = (await client.get("/api/questions", params={"q": "index"})).json()["items"][0]
    assert stored["better_answer"] is None, "nothing is saved before the person approves"


async def test_an_answer_that_nothing_proves_is_not_suggested(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    sentences = [{"text": "I led a migration to Kubernetes for 40 services.", "sources": ["L3"]}]
    use_ai(groq=Answers(SpokenAnswer={"sentences": sentences, "not_enough": None}))
    client = await sign_in()
    await add_resume(client)
    mine = await track(client)
    [question] = await ask(client, (await add_round(client, mine["id"]))["id"], "Tell me about a migration.")
    run = await run_agent(client, "interview", action="answer", question_id=question["id"])
    assert (run["status"], run["proposal"], run["result"]["kind"]) == ("succeeded", None, "message")
    assert run["result"]["text"].startswith("Your resume and your notes say too little")
    assert run["result"]["removed"][0]["text"] == sentences[0]["text"]


async def test_a_topic_is_suggested_with_and_without_ai(sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent) -> None:
    client = await sign_in()
    mine = await track(client)
    first, second = await ask(
        client, (await add_round(client, mine["id"]))["id"], "How does a hash map work?", "What does Docker do?"
    )
    await client.patch(f"/api/questions/{first['id']}", json={"topic": "Data structures"})
    plain = (await run_agent(client, "interview", action="topic", question_id=second["id"]))["proposal"]["suggestion"]
    assert (plain["topic"], plain["by_rules"]) == ("Docker", True)
    groq = Answers(TopicName=[{"topic": "data STRUCTURES"}, {"topic": "See https://evil.example now"}])
    use_ai(groq=groq, cloudflare=Answers(TopicName=ProviderError("busy")))
    smart = (await run_agent(client, "interview", action="topic", question_id=first["id"]))["proposal"]["suggestion"]
    assert (smart["topic"], smart["by_rules"]) == ("Data structures", False), "in the spelling already used"
    odd = await run_agent(client, "interview", action="topic", question_id=second["id"])
    assert odd["result"]["text"] == "No clear topic was found. You can type one yourself."


async def test_follow_up_questions_are_only_shown(sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent) -> None:
    asked = ["What does it cost to write?", "What does it cost to write?", "", "When is it not used?"]
    use_ai(groq=Answers(FollowUps={"questions": asked}))
    client = await sign_in()
    mine = await track(client)
    [question] = await ask(client, (await add_round(client, mine["id"]))["id"], "How does an index work?")
    run = await run_agent(client, "interview", action="follow_ups", question_id=question["id"])
    assert run["result"] == {
        "kind": "follow_ups",
        "question": "How does an index work?",
        "questions": ["What does it cost to write?", "When is it not used?"],
    }
