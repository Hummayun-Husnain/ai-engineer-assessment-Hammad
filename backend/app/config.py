"""
Centralized configuration. Loaded once at import time from environment
variables / a .env file. Keeping this in one place makes it obvious what
external dependencies the service has, and makes it easy to fail fast with
a clear error instead of a confusing downstream 401/404.
"""
import os
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

SUPERHERO_API_TOKEN = os.getenv("SUPERHERO_API_TOKEN", "")
SUPERHERO_API_URL = "https://superheroapi.com/api"

# Frontend origin allowed to call this API directly (CORS). Defaults to the
# local Node dev server. Only used as a safety net -- the Node BFF is the
# primary caller and proxies requests server-to-server.
ALLOWED_ORIGIN = os.getenv("ALLOWED_ORIGIN", "http://localhost:3000")

REQUEST_TIMEOUT_SECONDS = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "15"))


def require_keys() -> list[str]:
    """Return a list of human-readable problems with the current config.
    Empty list means config is OK. Called at startup and surfaced as a
    clear error rather than letting the first request fail obscurely."""
    problems = []
    if not GROQ_API_KEY:
        problems.append("GROQ_API_KEY is not set")
    if not SUPERHERO_API_TOKEN:
        problems.append("SUPERHERO_API_TOKEN is not set")
    return problems
