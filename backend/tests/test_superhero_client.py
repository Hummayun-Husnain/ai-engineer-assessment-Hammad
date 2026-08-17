import pytest
import respx
from httpx import Response

from app.config import SUPERHERO_API_TOKEN, SUPERHERO_API_URL
from app.clients.superhero_client import search_superhero, SuperheroAPIError


@pytest.mark.asyncio
@respx.mock
async def test_search_found():
    url = f"{SUPERHERO_API_URL}/{SUPERHERO_API_TOKEN}/search/batman"
    respx.get(url).mock(return_value=Response(200, json={
        "response": "success",
        "results": [{
            "name": "Batman",
            "biography": {"full-name": "Bruce Wayne", "publisher": "DC Comics",
                           "alignment": "good", "first-appearance": "Detective Comics #27"},
            "powerstats": {"intelligence": "100", "strength": "26"},
            "work": {"occupation": "CEO of Wayne Enterprises"},
        }],
    }))

    result = await search_superhero("batman")

    assert result["found"] is True
    assert result["results"][0]["name"] == "Batman"
    assert result["results"][0]["full_name"] == "Bruce Wayne"


@pytest.mark.asyncio
@respx.mock
async def test_search_not_found():
    url = f"{SUPERHERO_API_URL}/{SUPERHERO_API_TOKEN}/search/qwertyzzz"
    respx.get(url).mock(return_value=Response(200, json={"response": "error"}))

    result = await search_superhero("qwertyzzz")

    assert result == {"found": False, "results": [], "matched_name": None}


@pytest.mark.asyncio
@respx.mock
async def test_search_auth_failure_raises():
    url = f"{SUPERHERO_API_URL}/{SUPERHERO_API_TOKEN}/search/batman"
    respx.get(url).mock(return_value=Response(401))

    with pytest.raises(SuperheroAPIError):
        await search_superhero("batman")


@pytest.mark.asyncio
@respx.mock
async def test_search_server_error_raises():
    url = f"{SUPERHERO_API_URL}/{SUPERHERO_API_TOKEN}/search/batman"
    respx.get(url).mock(return_value=Response(500))

    with pytest.raises(SuperheroAPIError):
        await search_superhero("batman")


@pytest.mark.asyncio
@respx.mock
async def test_search_follows_redirect():
    """superheroapi.com sometimes issues a 302 before the real JSON response
    (e.g. http->https). The client must follow it rather than trying to
    parse the empty redirect body as JSON."""
    original_url = f"{SUPERHERO_API_URL}/{SUPERHERO_API_TOKEN}/search/batman"
    redirected_url = f"{SUPERHERO_API_URL}/{SUPERHERO_API_TOKEN}/search/batman/"

    respx.get(original_url).mock(
        return_value=Response(302, headers={"Location": redirected_url})
    )
    respx.get(redirected_url).mock(
        return_value=Response(200, json={
            "response": "success",
            "results": [{"name": "Batman", "biography": {}, "work": {}}],
        })
    )

    result = await search_superhero("batman")

    assert result["found"] is True
    assert result["results"][0]["name"] == "Batman"


@pytest.mark.asyncio
@respx.mock
async def test_search_non_json_response_raises_clear_error():
    url = f"{SUPERHERO_API_URL}/{SUPERHERO_API_TOKEN}/search/batman"
    respx.get(url).mock(return_value=Response(200, text="<html>not json</html>"))

    with pytest.raises(SuperheroAPIError):
        await search_superhero("batman")


@pytest.mark.asyncio
@respx.mock
async def test_search_falls_back_to_known_alias():
    literal_url = f"{SUPERHERO_API_URL}/{SUPERHERO_API_TOKEN}/search/Spiderman"
    alias_url = f"{SUPERHERO_API_URL}/{SUPERHERO_API_TOKEN}/search/Spider-Man"

    respx.get(literal_url).mock(return_value=Response(200, json={"response": "error"}))
    respx.get(alias_url).mock(return_value=Response(200, json={
        "response": "success",
        "results": [{"name": "Spider-Man", "biography": {"full-name": "Peter Parker"}, "work": {}}],
    }))

    result = await search_superhero("Spiderman")

    assert result["found"] is True
    assert result["matched_name"] == "Spider-Man"
    assert result["results"][0]["full_name"] == "Peter Parker"


@pytest.mark.asyncio
@respx.mock
async def test_search_falls_back_to_hyphen_space_variant():
    """A name typed with a hyphen where the API's own record uses a
    space (or vice versa) should be retried mechanically, even for a
    name with no known-alias entry -- isolates the mechanical-rewrite
    path from the alias-table path."""
    literal_url = f"{SUPERHERO_API_URL}/{SUPERHERO_API_TOKEN}/search/Ant-Man"
    variant_url = f"{SUPERHERO_API_URL}/{SUPERHERO_API_TOKEN}/search/Ant Man"

    respx.get(literal_url).mock(return_value=Response(200, json={"response": "error"}))
    respx.get(variant_url).mock(return_value=Response(200, json={
        "response": "success",
        "results": [{"name": "Ant-Man", "biography": {}, "work": {}}],
    }))

    result = await search_superhero("Ant-Man")

    assert result["found"] is True
    assert result["matched_name"] == "Ant Man"


@pytest.mark.asyncio
@respx.mock
async def test_search_gives_up_after_all_variants_fail():
    """If the literal query and every known/mechanical variant all come
    back empty, the lookup should cleanly report not-found rather than
    erroring or looping."""
    url = f"{SUPERHERO_API_URL}/{SUPERHERO_API_TOKEN}/search/Nonexistent-Hero"
    respx.get(url).mock(return_value=Response(200, json={"response": "error"}))
    url2 = f"{SUPERHERO_API_URL}/{SUPERHERO_API_TOKEN}/search/Nonexistent Hero"
    respx.get(url2).mock(return_value=Response(200, json={"response": "error"}))

    result = await search_superhero("Nonexistent-Hero")

    assert result == {"found": False, "results": [], "matched_name": None}
