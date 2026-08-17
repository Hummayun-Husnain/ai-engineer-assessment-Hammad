import json
import re

from app.clients.groq_client import chat_completion, GroqAPIError
from app.services.tools import TOOL_SCHEMAS, execute_tool_call
from app.schemas import Source

MAX_TOOL_ROUNDS = 3

SYSTEM_PROMPT = (
    "You are a helpful assistant that answers questions using two tools: "
    "search_superhero (comic-book characters) and search_movies (a small "
    "film dataset). Use whichever tool(s) are relevant to the user's "
    "question -- both if the question touches both topics. If a lookup "
    "comes back not-found, you may try again once with a corrected or "
    "alternate spelling of the name (e.g. 'Spiderman' -> 'Spider-Man'); "
    "if it still isn't found, say so honestly instead of guessing. "
    "If a question needs neither tool (e.g. general chit-chat), answer "
    "directly without calling any tool. Never write tool-call syntax as "
    "part of your answer text -- either call a tool properly or respond "
    "in plain language. "
    "Respond in plain conversational sentences only. Do not use Markdown "
    "formatting of any kind -- no tables, no bullet or numbered lists, no "
    "headings, no bold/italic asterisks, no pipe characters. The "
    "interface displays your answer as raw text, so Markdown syntax "
    "would show up as literal stray characters instead of formatting. "
    "If asked about multiple items (e.g. several characters or movies), "
    "describe them in a short flowing paragraph, not a list or table. "
    "Keep answers concise -- a few sentences at most."
)


def _strip_markdown_artifacts(text: str) -> str:
    lines = text.splitlines()
    kept = []
    for line in lines:
        stripped = line.strip()
        # Drop pure table-separator rows, e.g. "|---|---|" or "---|---".
        if stripped and re.fullmatch(r"[|\-:\s]+", stripped):
            continue
        kept.append(line)
    result = "\n".join(kept)

    result = re.sub(r"^#{1,6}\s*", "", result, flags=re.MULTILINE)  # headings
    result = result.replace("**", "").replace("__", "")  # bold
    result = re.sub(r"(?<!\w)\*(?!\s)(.+?)(?<!\s)\*(?!\w)", r"\1", result)  # *italics*
    result = re.sub(r"^\s*[-*]\s+", "", result, flags=re.MULTILINE)  # bullet markers
    result = re.sub(r"^\s*\d+\.\s+", "", result, flags=re.MULTILINE)  # numbered lists
    result = result.replace("|", " - ")  # any remaining table pipes
    result = re.sub(r"[ \t]+", " ", result)  # collapse spaces left by removals
    result = re.sub(r"\n{3,}", "\n\n", result)  # collapse excess blank lines
    return result.strip()


def _dedupe_sources(sources: list[Source]) -> list[Source]:
    seen = set()
    unique = []
    for s in sources:
        key = (s.type, s.detail)
        if key not in seen:
            seen.add(key)
            unique.append(s)
    return unique


async def answer_question(question: str) -> tuple[str, list[Source]]:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    sources: list[Source] = []

    for round_num in range(MAX_TOOL_ROUNDS):
        message = await chat_completion(messages, tools=TOOL_SCHEMAS)
        tool_calls = message.get("tool_calls")

        if not tool_calls:
            content = _strip_markdown_artifacts((message.get("content") or "").strip())
            if content:
                return content, _dedupe_sources(sources) or [
                    Source(type="none", detail="answered without a tool call")
                ]
            # Empty content with no tool call -- fall through and force
            # a final answer below rather than returning a blank string.
            break

        messages.append(message)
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

    final_message = await chat_completion(messages, tools=TOOL_SCHEMAS, tool_choice="none")
    answer = _strip_markdown_artifacts((final_message.get("content") or "").strip())

    return answer, _dedupe_sources(sources)
