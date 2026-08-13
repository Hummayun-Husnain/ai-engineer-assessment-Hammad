import pytest
from fastapi.testclient import TestClient

from app.main import app
import app.services.assistant as assistant_module
import app.services.tools as tools_module
from app.clients.groq_client import GroqAPIError

client = TestClient(app)


def test_ask_rejects_blank_question():
    resp = client.post("/ask", json={"question": "   "})
    assert resp.status_code == 422


def test_ask_rejects_missing_field():
    resp = client.post("/ask", json={})
    assert resp.status_code == 422


def test_ask_superhero_question(monkeypatch):
    """
    Simulates: user asks about Batman -> model requests the
    search_superhero tool -> we return a fake found-hero result -> model
    gives a final answer. Verifies the response shape and that the
    source is correctly attributed to the superhero_api.
    """
    calls = {"n": 0}

    async def fake_chat_completion(messages, tools=None):
        calls["n"] += 1
        if calls["n"] == 1:
            return {
                "role": "assistant",
                "content": None,
                "tool_calls": [{
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "search_superhero", "arguments": '{"name": "Batman"}'},
                }],
            }
        return {"role": "assistant", "content": "Batman is a DC Comics hero, real name Bruce Wayne."}

    async def fake_search_superhero(name):
        return {"found": True, "results": [{"name": "Batman", "full_name": "Bruce Wayne"}]}

    monkeypatch.setattr(assistant_module, "chat_completion", fake_chat_completion)
    monkeypatch.setattr(tools_module, "search_superhero", fake_search_superhero)

    resp = client.post("/ask", json={"question": "Who is Batman?"})

    assert resp.status_code == 200
    body = resp.json()
    assert "Batman" in body["answer"]
    assert body["sources"][0]["type"] == "superhero_api"
    assert body["sources"][0]["detail"] == "Batman"


def test_ask_direct_answer_without_tool_call(monkeypatch):
    async def fake_chat_completion(messages, tools=None):
        return {"role": "assistant", "content": "Hello! How can I help you today?"}

    monkeypatch.setattr(assistant_module, "chat_completion", fake_chat_completion)

    resp = client.post("/ask", json={"question": "hi there"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["sources"][0]["type"] == "none"


def test_ask_returns_502_on_groq_failure(monkeypatch):
    async def fake_chat_completion(messages, tools=None):
        raise GroqAPIError("provider is down")

    monkeypatch.setattr(assistant_module, "chat_completion", fake_chat_completion)

    resp = client.post("/ask", json={"question": "Who is Batman?"})

    assert resp.status_code == 502
    assert "provider is down" in resp.json()["detail"]


def test_ask_both_sources_deduped_and_combined(monkeypatch):
    """Question touching both a superhero and a movie should surface both sources."""
    calls = {"n": 0}

    async def fake_chat_completion(messages, tools=None):
        calls["n"] += 1
        if calls["n"] == 1:
            return {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {"id": "call_1", "type": "function",
                     "function": {"name": "search_superhero", "arguments": '{"name": "Batman"}'}},
                    {"id": "call_2", "type": "function",
                     "function": {"name": "search_movies", "arguments": '{"query": "The Dark Knight"}'}},
                ],
            }
        return {"role": "assistant", "content": "Batman appears in The Dark Knight (2008)."}

    async def fake_search_superhero(name):
        return {"found": True, "results": [{"name": "Batman"}]}

    monkeypatch.setattr(assistant_module, "chat_completion", fake_chat_completion)
    monkeypatch.setattr(tools_module, "search_superhero", fake_search_superhero)

    resp = client.post("/ask", json={"question": "Is Batman in The Dark Knight movie?"})

    assert resp.status_code == 200
    types = {s["type"] for s in resp.json()["sources"]}
    assert types == {"superhero_api", "movie_dataset"}
