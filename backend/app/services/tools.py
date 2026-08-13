"""
Defines the two tools the LLM can choose to call (OpenAI-style function
schemas) and dispatches an actual tool_call to the right local function.

This is the core design decision of the assessment: instead of writing a
hand-rolled keyword classifier to decide "is this a superhero question or
a movie question", the LLM itself decides which source(s) it needs by
choosing to call zero, one, or both tools -- which is exactly what the
brief asks for ("figure out what the question is about and use the right
source - or both"). The tradeoff is an extra model round trip vs. a
regex/keyword classifier; documented here because it's the kind of thing
worth being able to explain in the interview.
"""
from app.clients.superhero_client import search_superhero, SuperheroAPIError
from app.services.movie_search import search_movies
from app.schemas import Source

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "search_superhero",
            "description": (
                "Look up a superhero or supervillain by name to get their "
                "publisher, biography, powerstats, and alignment. Use this "
                "for any question about a specific comic-book character "
                "(Marvel, DC, or otherwise)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "The superhero or supervillain's name, e.g. 'Batman'",
                    }
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_movies",
            "description": (
                "Search a local dataset of well-known films (title, year, "
                "director, genre, plot) for movies matching a topic, title, "
                "director, or plot description. Use this for any question "
                "about films."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search terms, e.g. a movie title or plot keywords",
                    }
                },
                "required": ["query"],
            },
        },
    },
]


async def execute_tool_call(name: str, arguments: dict) -> tuple[str, Source]:
    """
    Run the named tool and return (result_text_for_llm, Source).
    Errors from underlying clients are caught and turned into a result
    string the LLM can react to ("not found", "unavailable") rather than
    blowing up the whole request -- a partial answer is more useful than
    a 500 when only one of two sources is down.
    """
    if name == "search_superhero":
        hero_name = arguments.get("name", "")
        try:
            result = await search_superhero(hero_name)
        except SuperheroAPIError as exc:
            return (
                f"Superhero API lookup failed: {exc}",
                Source(type="superhero_api", detail=f"{hero_name} (lookup failed)"),
            )
        if not result["found"]:
            return (
                f"No superhero found matching '{hero_name}'.",
                Source(type="superhero_api", detail=f"{hero_name} (not found)"),
            )
        return (
            str(result["results"]),
            Source(type="superhero_api", detail=hero_name),
        )

    if name == "search_movies":
        query = arguments.get("query", "")
        matches = search_movies(query)
        if not matches:
            return (
                f"No movies in the dataset match '{query}'.",
                Source(type="movie_dataset", detail=f"{query} (no match)"),
            )
        titles = ", ".join(m["title"] for m in matches)
        return (
            str(matches),
            Source(type="movie_dataset", detail=titles),
        )

    return (f"Unknown tool: {name}", Source(type="none", detail="unknown tool"))
