import httpx

from app.config import GROQ_API_KEY, GROQ_API_URL, GROQ_MODEL, REQUEST_TIMEOUT_SECONDS


class GroqAPIError(Exception):
    """Raised when the Groq API call fails (network, auth, 5xx, bad response)."""


async def _post_chat_completion(payload: dict) -> httpx.Response:
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            return await client.post(GROQ_API_URL, json=payload, headers=headers)
    except httpx.RequestError as exc:
        raise GroqAPIError(f"Network error calling Groq API: {exc}") from exc


async def chat_completion(
    messages: list[dict],
    tools: list[dict] | None = None,
    tool_choice: str = "auto",
) -> dict:
    if not GROQ_API_KEY:
        raise GroqAPIError("GROQ_API_KEY is not configured")

    payload = {
        "model": GROQ_MODEL,
        "messages": messages,
        "temperature": 0.2,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = tool_choice

    resp = await _post_chat_completion(payload)

    if resp.status_code == 400 and "tool_use_failed" in resp.text:
        retry_payload = {**payload, "temperature": 0.0}
        resp = await _post_chat_completion(retry_payload)

    if resp.status_code == 401:
        raise GroqAPIError("Groq API rejected the API key")
    if resp.status_code == 429:
        raise GroqAPIError("Groq API rate limit exceeded, try again shortly")
    if resp.status_code >= 400:
        raise GroqAPIError(f"Groq API error {resp.status_code}: {resp.text[:300]}")

    data = resp.json()
    try:
        return data["choices"][0]["message"]
    except (KeyError, IndexError) as exc:
        raise GroqAPIError(f"Unexpected Groq API response shape: {data}") from exc
