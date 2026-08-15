import os
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

SUPERHERO_API_TOKEN = os.getenv("SUPERHERO_API_TOKEN", "")
SUPERHERO_API_URL = "https://superheroapi.com/api"

ALLOWED_ORIGIN = os.getenv("ALLOWED_ORIGIN", "http://localhost:3000")

REQUEST_TIMEOUT_SECONDS = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "15"))


def require_keys() -> list[str]:
    problems = []
    if not GROQ_API_KEY:
        problems.append("GROQ_API_KEY is not set")
    if not SUPERHERO_API_TOKEN:
        problems.append("SUPERHERO_API_TOKEN is not set")
    return problems
