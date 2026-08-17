import httpx

from app.config import SUPERHERO_API_TOKEN, SUPERHERO_API_URL, REQUEST_TIMEOUT_SECONDS


class SuperheroAPIError(Exception):
    """Raised when the Superhero API call itself fails (network, auth, 5xx)."""


# The Superhero API does literal string matching against however it has a
# name stored -- it does not fuzzy-match spelling variants. A query for
# "Spiderman" genuinely returns nothing if their record is stored as
# "Spider-Man". This is a small, explicit list of known variants for
# commonly-mistyped characters, not general spell-checking -- it only
# covers names we've actually seen trip this up.
_KNOWN_ALIASES = {
    "spiderman": "Spider-Man",
    "spider man": "Spider-Man",
    "ironman": "Iron Man",
    "iron-man": "Iron Man",
    "antman": "Ant-Man",
    "ant man": "Ant-Man",
    "spiderwoman": "Spider-Woman",
    "spider woman": "Spider-Woman",
    "spidergwen": "Spider-Gwen",
    "wonderwoman": "Wonder Woman",
    "captainamerica": "Captain America",
}


def _mechanical_variants(name: str) -> list[str]:
    variants = []
    if "-" in name:
        variants.append(name.replace("-", " "))
    if " " in name:
        variants.append(name.replace(" ", "-"))
    return variants


def _candidate_names(name: str) -> list[str]:
    seen = {name}
    candidates = [name]

    alias = _KNOWN_ALIASES.get(name.strip().lower())
    if alias and alias not in seen:
        candidates.append(alias)
        seen.add(alias)

    for variant in _mechanical_variants(name):
        if variant not in seen:
            candidates.append(variant)
            seen.add(variant)

    return candidates


async def _query_once(name: str) -> dict | None:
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
        return None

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
    return trimmed

async def search_superhero(name: str) -> dict:
    if not SUPERHERO_API_TOKEN:
        raise SuperheroAPIError("SUPERHERO_API_TOKEN is not configured")

    for candidate in _candidate_names(name):
        results = await _query_once(candidate)
        if results is not None:
            return {"found": True, "results": results, "matched_name": candidate}

    return {"found": False, "results": [], "matched_name": None}
