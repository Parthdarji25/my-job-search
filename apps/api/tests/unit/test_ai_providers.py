"""What each provider client sends and how it reads answers and errors. No network is used."""

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
import respx

from app.ai.config import AIConfig, Limits, Model, Privacy, Task, ai_config
from app.ai.providers.base import ProviderError, TextRequest
from app.ai.providers.chat import CLOUDFLARE_URL, GROQ_URL, ChatProvider, CloudflareVectors, OllamaVectors
from app.ai.providers.gemini import GEMINI_URL, GeminiProvider

SHAPE = {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}
REQUEST = TextRequest("Be brief.", "Which city?", "Place", SHAPE, answer_tokens=100, temperature=0.2)
GROQ = f"{GROQ_URL}/chat/completions"
CLOUDFLARE = f"{CLOUDFLARE_URL}/abc/ai"
CHAT_ANSWER = {
    "choices": [{"message": {"content": '{"city":"Pune"}'}, "finish_reason": "stop"}],
    "usage": {"prompt_tokens": 40, "completion_tokens": 9},
}


@pytest.fixture
async def http() -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient() as client:
        yield client


def model(name: str) -> Model:
    return ai_config().models[name]


def groq(http: httpx.AsyncClient) -> ChatProvider:
    return ChatProvider(http, GROQ_URL, "secret", json_mode="strict", limit_field="max_completion_tokens")


@respx.mock
async def test_groq_gets_a_strict_schema_and_a_token_limit(http: httpx.AsyncClient) -> None:
    route = respx.post(GROQ).respond(json=CHAT_ANSWER)
    reply = await groq(http).complete(model("groq-small"), REQUEST)
    assert (reply.text, reply.input_tokens, reply.output_tokens, reply.cut_off) == ('{"city":"Pune"}', 40, 9, False)
    sent = route.calls.last.request
    assert sent.headers["authorization"] == "Bearer secret"
    assert json.loads(sent.content) == {
        "model": "openai/gpt-oss-20b",
        "messages": [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "Which city?"}],
        "max_completion_tokens": 500,
        "temperature": 0.2,
        "reasoning_effort": "low",
        "include_reasoning": False,
        "response_format": {"type": "json_schema", "json_schema": {"name": "Place", "strict": True, "schema": SHAPE}},
    }


@respx.mock
@pytest.mark.parametrize("wrapped", [False, True])
async def test_cloudflare_gets_the_schema_in_the_question(http: httpx.AsyncClient, wrapped: bool) -> None:
    answer: dict[str, Any] = {"choices": [{"message": {"content": "ok"}, "finish_reason": "length"}]}
    route = respx.post(f"{CLOUDFLARE}/v1/chat/completions").respond(
        json={"result": answer, "success": True} if wrapped else answer
    )
    provider = ChatProvider(http, f"{CLOUDFLARE}/v1", "secret", json_mode="prompt")
    reply = await provider.complete(model("cloudflare-large"), REQUEST)
    assert (reply.text, reply.input_tokens, reply.output_tokens, reply.cut_off) == ("ok", None, None, True)
    sent = json.loads(route.calls.last.request.content)
    assert "response_format" not in sent
    assert json.dumps(SHAPE, separators=(",", ":")) in sent["messages"][0]["content"]
    assert sent["max_tokens"] == 100 + model("cloudflare-large").reasoning_tokens


@respx.mock
async def test_gemini_key_travels_in_a_header_never_in_the_address(http: httpx.AsyncClient) -> None:
    route = respx.post(f"{GEMINI_URL}/models/gemini-3.5-flash-lite:generateContent").respond(
        json={
            "candidates": [{"content": {"parts": [{"text": '{"city":'}, {"text": '"Pune"}'}]}, "finishReason": "STOP"}],
            "usageMetadata": {"promptTokenCount": 30, "candidatesTokenCount": 8, "thoughtsTokenCount": 2},
        }
    )
    reply = await GeminiProvider(http, "secret").complete(model("gemini-small"), REQUEST)
    assert (reply.text, reply.input_tokens, reply.output_tokens) == ('{"city":"Pune"}', 30, 10)
    sent = route.calls.last.request
    assert sent.headers["x-goog-api-key"] == "secret" and "secret" not in str(sent.url)
    settings = json.loads(sent.content)["generationConfig"]
    assert settings["responseMimeType"] == "application/json" and settings["responseJsonSchema"] == SHAPE


@respx.mock
async def test_a_question_gemini_blocks_is_refused(http: httpx.AsyncClient) -> None:
    respx.post(url__startswith=GEMINI_URL).respond(json={"promptFeedback": {"blockReason": "SAFETY"}})
    with pytest.raises(ProviderError) as caught:
        await GeminiProvider(http, "secret").complete(model("gemini-small"), REQUEST)
    assert caught.value.problem == "refused"


@respx.mock
@pytest.mark.parametrize(
    ("answer", "problem", "wait", "until_tomorrow"),
    [
        (httpx.Response(429, headers={"retry-after": "2"}, json={"error": {"message": "x"}}), "limit", 2.0, False),
        (httpx.Response(429, text="slow down"), "limit", None, False),
        (httpx.Response(429, json={"errors": [{"code": 3036, "message": "used up"}]}), "limit", None, True),
        (httpx.Response(429, json={"errors": [{"code": 3040, "message": "no capacity"}]}), "busy", None, False),
        (httpx.Response(503, headers={"retry-after": "7"}, text="<html>"), "busy", 7.0, False),
        (httpx.Response(500, json={"error": {}}), "busy", None, False),
        (httpx.Response(408, json={"errors": [{"code": 3007}]}), "slow", None, False),
        (httpx.Response(401, json={"error": {"message": "bad key"}}), "refused", None, False),
        (httpx.Response(413, json={"error": {"message": "too large"}}), "refused", None, False),
        (httpx.Response(400, json={"error": {"code": "json_validate_failed"}}), "unfit", None, False),
        (httpx.Response(400, json={"error": {"message": "unknown field"}}), "refused", None, False),
        (httpx.Response(200, text="<html>welcome</html>"), "busy", None, False),
        (httpx.Response(200, json={"choices": []}), "busy", None, False),
        (httpx.ConnectError("no route"), "busy", None, False),
        (httpx.ReadTimeout("late"), "slow", None, False),
    ],
)
async def test_every_failure_has_a_kind(
    http: httpx.AsyncClient,
    answer: httpx.Response | Exception,
    problem: str,
    wait: float | None,
    until_tomorrow: bool,
) -> None:
    respx.post(GROQ).mock(side_effect=[answer])
    with pytest.raises(ProviderError) as caught:
        await groq(http).complete(model("groq-small"), REQUEST)
    error = caught.value
    assert (error.problem, error.retry_after, error.until_tomorrow) == (problem, wait, until_tomorrow)


@respx.mock
async def test_an_error_never_repeats_the_question(http: httpx.AsyncClient) -> None:
    """Groq puts the failed text into its error. It must not reach a log."""
    respx.post(GROQ).respond(400, json={"error": {"message": "x", "failed_generation": "private resume line"}})
    with pytest.raises(ProviderError) as caught:
        await groq(http).complete(model("groq-small"), REQUEST)
    assert "private" not in str(caught.value) and caught.value.__cause__ is None


@respx.mock
async def test_vectors_come_back_one_per_text(http: httpx.AsyncClient) -> None:
    address = f"{CLOUDFLARE}/run/@cf/baai/bge-m3"
    route = respx.post(address).respond(json={"result": {"shape": [2, 2], "data": [[1, 0], [0, 1]]}, "success": True})
    provider = CloudflareVectors(http, CLOUDFLARE, "secret")
    reply = await provider.embed(model("cloudflare-embeddings"), ["a", "b"])
    assert reply.vectors == [[1.0, 0.0], [0.0, 1.0]]
    assert json.loads(route.calls.last.request.content) == {"text": ["a", "b"]}
    respx.post(address).respond(json={"result": {"data": [[1, 0]]}, "success": True})
    with pytest.raises(ProviderError):
        await provider.embed(model("cloudflare-embeddings"), ["a", "b"])


@respx.mock
async def test_ollama_speaks_the_same_language(http: httpx.AsyncClient) -> None:
    respx.post("http://localhost:11434/v1/chat/completions").respond(json=CHAT_ANSWER)
    respx.post("http://localhost:11434/api/embed").respond(json={"embeddings": [[0.5]], "prompt_eval_count": 3})
    config = ai_config().with_local("qwen3:4b", "bge-m3")
    text = ChatProvider(http, "http://localhost:11434/v1", "", json_mode="schema")
    assert (await text.complete(config.models["local"], REQUEST)).text == '{"city":"Pune"}'
    vectors = await OllamaVectors(http, "http://localhost:11434").embed(config.models["local-embeddings"], ["a"])
    assert (vectors.vectors, vectors.input_tokens) == ([[0.5]], 3)
    assert all(route.models[0].use == "local" for route in config.tasks.values())


def test_prepared_answers_have_no_limits_but_keep_the_routes() -> None:
    config = ai_config().without_limits()
    assert config.tasks == ai_config().tasks
    assert all(found.limits == Limits() and found.neurons(1_000_000, 1) == 0 for found in config.models.values())


def test_settings_refuse_a_route_that_would_leak_personal_data() -> None:
    values = ai_config().model_dump(mode="json")
    values["tasks"]["write"]["models"].append("gemini-small")
    with pytest.raises(ValueError, match="may not get personal data"):
        AIConfig.model_validate(values)


def test_settings_match_the_table_in_the_requirements() -> None:
    config = ai_config()
    routes = {task: [config.models[choice.use].name for choice in config.tasks[task].models] for task in Task}
    assert routes == {
        Task.WRITE: ["groq/openai/gpt-oss-120b", "cloudflare/openai/gpt-oss-120b", "groq/qwen/qwen3.8-27b"],
        Task.EXPLAIN: ["groq/qwen/qwen3.8-27b", "groq/openai/gpt-oss-120b", "cloudflare/openai/gpt-oss-20b"],
        Task.CLASSIFY: ["groq/openai/gpt-oss-20b", "cloudflare/openai/gpt-oss-20b"],
        Task.EXTRACT_PUBLIC: ["gemini/gemini-3.5-flash-lite", "groq/openai/gpt-oss-20b"],
        Task.EXTRACT_PASTED: ["groq/openai/gpt-oss-20b", "cloudflare/openai/gpt-oss-20b"],
    }
    personal = {task for task in Task if config.tasks[task].privacy is Privacy.PERSONAL}
    assert personal == set(Task) - {Task.EXTRACT_PUBLIC}
    assert {name for name, provider in config.providers.items() if not provider.personal_data} == {"gemini"}


def test_neurons_follow_the_published_prices() -> None:
    assert model("cloudflare-large").neurons(4000, 1500) == 230
    assert model("cloudflare-embeddings").neurons(10_000, 0) == 11
    assert model("groq-large").neurons(4000, 1500) == 0
