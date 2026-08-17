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

        matched_name = result.get("matched_name") or hero_name
        detail = matched_name if matched_name == hero_name else f"{matched_name} (queried as '{hero_name}')"
        return (
            str(result["results"]),
            Source(type="superhero_api", detail=detail),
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
