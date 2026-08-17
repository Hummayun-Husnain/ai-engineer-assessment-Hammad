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
    calls = {"n": 0}

    async def fake_chat_completion(messages, tools=None, tool_choice="auto"):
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
    async def fake_chat_completion(messages, tools=None, tool_choice="auto"):
        return {"role": "assistant", "content": "Hello! How can I help you today?"}

    monkeypatch.setattr(assistant_module, "chat_completion", fake_chat_completion)

    resp = client.post("/ask", json={"question": "hi there"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["sources"][0]["type"] == "none"


def test_ask_returns_502_on_groq_failure(monkeypatch):
    async def fake_chat_completion(messages, tools=None, tool_choice="auto"):
        raise GroqAPIError("provider is down")

    monkeypatch.setattr(assistant_module, "chat_completion", fake_chat_completion)

    resp = client.post("/ask", json={"question": "Who is Batman?"})

    assert resp.status_code == 502
    assert "provider is down" in resp.json()["detail"]


def test_ask_both_sources_deduped_and_combined(monkeypatch):
    """Question touching both a superhero and a movie should surface both sources."""
    calls = {"n": 0}

    async def fake_chat_completion(messages, tools=None, tool_choice="auto"):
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


def test_ask_retries_lookup_with_corrected_name(monkeypatch):
    """
    Reproduces the 'Spiderman' -> not found -> 'Spider-Man' -> found flow.
    The model should be allowed a second tool-calling round to correct a
    failed lookup, rather than being forced into plain text after one
    round (which previously caused it to hallucinate fake tool-call
    syntax as its answer).
    """
    calls = {"n": 0}

    async def fake_chat_completion(messages, tools=None, tool_choice="auto"):
        calls["n"] += 1
        if calls["n"] == 1:
            return {
                "role": "assistant", "content": None,
                "tool_calls": [{"id": "call_1", "type": "function",
                                 "function": {"name": "search_superhero",
                                              "arguments": '{"name": "Spiderman"}'}}],
            }
        if calls["n"] == 2:
            # Model retries with a corrected spelling after a not-found.
            return {
                "role": "assistant", "content": None,
                "tool_calls": [{"id": "call_2", "type": "function",
                                 "function": {"name": "search_superhero",
                                              "arguments": '{"name": "Spider-Man"}'}}],
            }
        return {"role": "assistant", "content": "Spider-Man is a Marvel hero, real name Peter Parker."}

    async def fake_search_superhero(name):
        if name == "Spiderman":
            return {"found": False, "results": []}
        return {"found": True, "results": [{"name": "Spider-Man"}]}

    monkeypatch.setattr(assistant_module, "chat_completion", fake_chat_completion)
    monkeypatch.setattr(tools_module, "search_superhero", fake_search_superhero)

    resp = client.post("/ask", json={"question": "Who is Spiderman?"})

    assert resp.status_code == 200
    body = resp.json()
    assert "Peter Parker" in body["answer"]
    assert calls["n"] == 3
    details = [s["detail"] for s in body["sources"]]
    assert "Spiderman (not found)" in details
    assert "Spider-Man" in details


def test_ask_forces_plain_answer_after_max_rounds(monkeypatch):
    """If the model keeps requesting tools past the round cap, the final
    call must force tool_choice="none" so the model is required to
    answer in plain text instead of looping or emitting fake tool-call
    syntax. Tools stay attached on this call (not dropped entirely) --
    see the comment in assistant.py for why that distinction matters."""
    calls = {"n": 0}

    async def fake_chat_completion(messages, tools=None, tool_choice="auto"):
        calls["n"] += 1
        if tool_choice == "none":
            # The forced final call: must answer in plain text.
            return {"role": "assistant", "content": "I couldn't find that character."}
        # Every round-limited call still offers a tool call.
        return {
            "role": "assistant", "content": None,
            "tool_calls": [{"id": f"call_{calls['n']}", "type": "function",
                             "function": {"name": "search_superhero",
                                          "arguments": '{"name": "Nobody"}'}}],
        }

    async def fake_search_superhero(name):
        return {"found": False, "results": []}

    monkeypatch.setattr(assistant_module, "chat_completion", fake_chat_completion)
    monkeypatch.setattr(tools_module, "search_superhero", fake_search_superhero)

    resp = client.post("/ask", json={"question": "Who is Nobody?"})

    assert resp.status_code == 200
    assert "couldn't find" in resp.json()["answer"]
    # 3 tool-offering rounds + 1 forced final call with tool_choice="none".
    assert calls["n"] == 4


def test_ask_final_call_still_receives_tools_and_none_choice(monkeypatch):
    """Regression test for the specific bug this fix addresses: even on
    the forced final call, `tools` must still be passed (not omitted)
    alongside tool_choice="none". Some models only get their output
    structurally constrained away from tool-call syntax when both are
    present together; dropping `tools` entirely can let the model still
    attempt a tool call as free text, which Groq rejects as
    tool_use_failed."""
    calls = {"n": 0}
    seen_final_call_args = {}

    async def fake_chat_completion(messages, tools=None, tool_choice="auto"):
        calls["n"] += 1
        if calls["n"] <= 3:
            return {
                "role": "assistant", "content": None,
                "tool_calls": [{"id": f"call_{calls['n']}", "type": "function",
                                 "function": {"name": "search_superhero",
                                              "arguments": '{"name": "Nobody"}'}}],
            }
        seen_final_call_args["tools"] = tools
        seen_final_call_args["tool_choice"] = tool_choice
        return {"role": "assistant", "content": "Final answer."}

    async def fake_search_superhero(name):
        return {"found": False, "results": []}

    monkeypatch.setattr(assistant_module, "chat_completion", fake_chat_completion)
    monkeypatch.setattr(tools_module, "search_superhero", fake_search_superhero)

    resp = client.post("/ask", json={"question": "Who is Nobody?"})

    assert resp.status_code == 200
    assert seen_final_call_args["tools"] is not None
    assert seen_final_call_args["tool_choice"] == "none"
