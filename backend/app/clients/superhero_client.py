"""
Thin wrapper around the Superhero API (superheroapi.com).
Kept separate from the routing/LLM logic so it can be unit tested in
isolation with a mocked HTTP layer, and so the tool-calling layer doesn't
need to know about HTTP status codes or the API's response shape.
"""
import httpx

from app.config import SUPERHERO_API_TOKEN, SUPERHERO_API_URL, REQUEST_TIMEOUT_SECONDS


class SuperheroAPIError(Exception):
    """Raised when the Superhero API call itself fails (network, auth, 5xx)."""


async def search_superhero(name: str) -> dict:
    """
    Look up a superhero by name.

    Returns a dict:
      {"found": True, "results": [ {name, full_name, publisher, powerstats, ...}, ... ]}
    or
      {"found": False, "results": []}

    Raises SuperheroAPIError only for actual transport/auth failures --
    "character not found" is a normal, expected outcome and is NOT an
    error, so the LLM can react to it gracefully instead of the request
    500ing.
    """
    if not SUPERHERO_API_TOKEN:
        raise SuperheroAPIError("SUPERHERO_API_TOKEN is not configured")

    url = f"{SUPERHERO_API_URL}/{SUPERHERO_API_TOKEN}/search/{name}"

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS, follow_redirects=True) as client:
            resp = await client.get(url)
    except httpx.RequestError as exc:
        raise SuperheroAPIError(f"Network error calling Superhero API: {exc}") from exc

    if resp.status_code == 401 or resp.status_code == 403:
        raise SuperheroAPIError("Superhero API rejected the access token")
    if resp.status_code >= 500:
        raise SuperheroAPIError(f"Superhero API server error: {resp.status_code}")

    try:
        data = resp.json()
    except ValueError as exc:
        raise SuperheroAPIError(
            f"Superhero API returned a non-JSON response (status {resp.status_code})"
        ) from exc

    # The API returns {"response": "success"|"error", "results": [...] }
    if data.get("response") != "success" or not data.get("results"):
        return {"found": False, "results": []}

    # Trim each result down to the fields actually useful for answering
    # trivia questions -- the raw payload is large and mostly irrelevant.
    trimmed = []
    for r in data["results"][:5]:
        trimmed.append({
            "name": r.get("name"),
            "full_name": r.get("biography", {}).get("full-name"),
            "publisher": r.get("biography", {}).get("publisher"),
            "alignment": r.get("biography", {}).get("alignment"),
            "powerstats": r.get("powerstats"),
            "occupation": r.get("work", {}).get("occupation"),
            "first_appearance": r.get("biography", {}).get("first-appearance"),
        })

    return {"found": True, "results": trimmed}
