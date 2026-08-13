"""
Orchestrates a single /ask request:
  1. Send the question to Groq along with the two available tools.
  2. If the model requests tool call(s), execute them locally.
  3. Send the tool results back to the model for a final natural-language
     answer.
  4. Return the answer plus a de-duplicated list of sources actually used.

Capped at one round of tool calls (not an open-ended agent loop) -- for a
two-tool, single-turn Q&A endpoint an unbounded loop adds latency and
failure surface without adding capability. If the model asks for tools
again after that, we just answer with whatever we have rather than
looping indefinitely.
"""
import json

from app.clients.groq_client import chat_completion, GroqAPIError
from app.services.tools import TOOL_SCHEMAS, execute_tool_call
from app.schemas import Source

SYSTEM_PROMPT = (
    "You are a helpful assistant that answers questions using two tools: "
    "search_superhero (comic-book characters) and search_movies (a small "
    "film dataset). Use whichever tool(s) are relevant to the user's "
    "question -- both if the question touches both topics. If a question "
    "needs neither tool (e.g. general chit-chat), answer directly without "
    "calling any tool. Always base your answer only on the tool results "
    "you receive; if a lookup comes back not-found, say so honestly "
    "instead of guessing. Keep answers concise."
)


async def answer_question(question: str) -> tuple[str, list[Source]]:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]

    first_message = await chat_completion(messages, tools=TOOL_SCHEMAS)
    tool_calls = first_message.get("tool_calls")

    if not tool_calls:
        # Model answered directly with no source needed.
        return first_message.get("content", "").strip(), [
            Source(type="none", detail="answered without a tool call")
        ]

    # Append the assistant's tool-call message, then one result message
    # per tool call, then ask again for the final natural-language answer.
    messages.append(first_message)

    sources: list[Source] = []
    for call in tool_calls:
        fn_name = call["function"]["name"]
        try:
            fn_args = json.loads(call["function"]["arguments"] or "{}")
        except json.JSONDecodeError:
            fn_args = {}

        result_text, source = await execute_tool_call(fn_name, fn_args)
        sources.append(source)

        messages.append({
            "role": "tool",
            "tool_call_id": call["id"],
            "content": result_text,
        })

    final_message = await chat_completion(messages)
    answer = final_message.get("content", "").strip()

    # De-duplicate sources (e.g. same tool called twice with same args).
    seen = set()
    unique_sources = []
    for s in sources:
        key = (s.type, s.detail)
        if key not in seen:
            seen.add(key)
            unique_sources.append(s)

    return answer, unique_sources
