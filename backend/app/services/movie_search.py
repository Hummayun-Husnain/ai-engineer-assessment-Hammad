"""
Simple keyword-overlap retrieval over the local movie dataset.

Deliberately NOT a vector search / embeddings setup: the dataset is 15
records, so a full RAG pipeline would be over-engineering for the scope of
this assessment. This is the documented tradeoff -- an embeddings-based
retriever (e.g. pgvector, FAISS) is the obvious next step if the dataset
grew past a few hundred entries.
"""
import json
import re
from pathlib import Path
from functools import lru_cache

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "movies.json"

_STOPWORDS = {
    "the", "a", "an", "is", "in", "of", "and", "to", "who", "what", "when",
    "where", "did", "does", "do", "was", "were", "movie", "film", "about",
    "for", "on", "by", "with", "it", "its", "this", "that",
}


@lru_cache(maxsize=1)
def _load_movies() -> list[dict]:
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9']+", text.lower())
    return {w for w in words if w not in _STOPWORDS}


def search_movies(query: str, top_k: int = 2) -> list[dict]:
    """
    Score every movie by token overlap between the query and
    (title + director + genres + plot), return the top_k matches.
    Returns [] if nothing scores above zero -- callers should treat that
    as "not found in the dataset", not an error.
    """
    query_tokens = _tokenize(query)
    if not query_tokens:
        return []

    scored = []
    for movie in _load_movies():
        haystack = " ".join([
            movie["title"],
            movie["director"],
            " ".join(movie["genre"]),
            movie["plot"],
        ])
        movie_tokens = _tokenize(haystack)

        # Title matches are weighted heavily -- "tell me about Inception"
        # should always surface Inception even though the plot text
        # shares few words with the question.
        title_tokens = _tokenize(movie["title"])
        score = len(query_tokens & movie_tokens) + 3 * len(query_tokens & title_tokens)

        if score > 0:
            scored.append((score, movie))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [movie for _, movie in scored[:top_k]]
