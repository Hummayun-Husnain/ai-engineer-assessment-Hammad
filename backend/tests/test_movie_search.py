from app.services.movie_search import search_movies


def test_finds_movie_by_title():
    results = search_movies("tell me about Inception")
    assert results
    assert results[0]["title"] == "Inception"


def test_finds_movie_by_plot_keywords():
    results = search_movies("movie about dreams and a thief who steals secrets")
    titles = [m["title"] for m in results]
    assert "Inception" in titles


def test_finds_movie_by_director():
    results = search_movies("what did Christopher Nolan direct about a wormhole")
    titles = [m["title"] for m in results]
    assert "Interstellar" in titles


def test_no_match_returns_empty_list():
    results = search_movies("xyzzy plugh nonsense query with no overlap")
    assert results == []


def test_empty_query_returns_empty_list():
    assert search_movies("") == []


def test_respects_top_k():
    results = search_movies("Christopher Nolan movie", top_k=2)
    assert len(results) <= 2
