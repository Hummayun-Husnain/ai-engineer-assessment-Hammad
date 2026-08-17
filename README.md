# AI Engineer Assessment

A chatbot with a single `POST /ask` endpoint that answers questions about
superheroes (via the [Superhero API](https://superheroapi.com)) and a small
local movie dataset — figuring out on its own which source(s) a question
needs. Backend is FastAPI; there's also a minimal Node/Express chat UI on
top of it.

## How it decides which source to use

Rather than a hand-written keyword classifier, the LLM (via Groq) is given
two **tools** — `search_superhero` and `search_movies` — and decides for
itself which to call based on the question, including calling both for a
question that touches both topics. This maps directly onto "figure out
what the question is about and use the right source." Every response
includes a `sources` list showing exactly which lookups were used (or
`none` if the model answered without needing a tool).

## Project structure

```
backend/     FastAPI app (the actual assessment deliverable)
frontend/    Node/Express chat UI + proxy (optional, for convenience)
```

## Setup

**1. Get free API keys**
- Groq: https://console.groq.com (email sign-up)
- Superhero API: https://superheroapi.com (sign in with GitHub)

**2. Backend**
```bash
cd backend
python3 -m venv venv
venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env            # then fill in GROQ_API_KEY and SUPERHERO_API_TOKEN
python -m uvicorn app.main:app --reload --port 8000
```
Backend now runs at `http://localhost:8000`.

**3. Frontend (optional UI)**
```bash
cd frontend
npm install
cp .env.example .env            # defaults point at localhost:8000, adjust if needed
npm start
```
Open `http://localhost:3000` in a browser.

## Running tests

```bash
cd backend
venv/Scripts/activate
pytest -v
```
16 tests covering: input validation, the movie-dataset keyword search, the
Superhero API client (mocked HTTP, including not-found/auth/5xx cases),
and the full `/ask` flow end-to-end with the LLM and tool calls mocked.

## API

```
POST /ask
{ "question": "Who is Batman, and is he in The Dark Knight?" }

200 OK
{
  "answer": "Batman (real name Bruce Wayne) is a DC Comics hero...",
  "sources": [
    { "type": "superhero_api", "detail": "Batman" },
    { "type": "movie_dataset", "detail": "The Dark Knight" }
  ]
}
```

## Notable design decisions / cut corners

- **Movie search is keyword-overlap, not embeddings.** The dataset is 15
  hardcoded movies — a vector DB would be over-engineering at this scale.
  Would swap to embeddings (e.g. pgvector) if the dataset grew.
- **Tool-calling loop is capped at one round.** Simpler and enough for a
  two-tool Q&A endpoint; not a general-purpose agent loop.
- **No auth / rate limiting on `/ask`.** Out of scope for the assessment;
  would add API-key auth and per-IP rate limiting before any real deploy.
- **No conversation history / multi-turn memory.** Each request is
  stateless, matching the single-endpoint spec.
- **Node frontend is a BFF proxy**, not calling FastAPI directly from the
  browser — keeps the backend URL server-side and avoids CORS.
