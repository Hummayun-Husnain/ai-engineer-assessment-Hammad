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

    assert result == {"found": False, "results": []}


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
