/**
 * Minimal Express "backend-for-frontend" (BFF):
 *  - serves the static chat page
 *  - proxies POST /api/ask to the FastAPI service
 *
 * Why a proxy instead of the browser calling FastAPI directly?
 *  - Keeps the real backend URL out of client-side JS (config lives in
 *    server-side env vars, not shipped to the browser).
 *  - Sidesteps CORS entirely for the common case.
 *  - Gives us one obvious place to add things like request logging,
 *    caching, or auth in front of the AI backend later, without touching
 *    the Python service.
 * The tradeoff is an extra network hop / extra process to run and
 * deploy -- reasonable here since the task asked for a Node.js UI layer.
 */
require('dotenv').config();
const express = require('express');
const fetch = require('node-fetch');
const path = require('path');

const app = express();
const PORT = process.env.PORT || 3000;
const BACKEND_URL = process.env.BACKEND_URL || 'http://localhost:8000';

app.use(express.json({ limit: '10kb' }));
app.use(express.static(path.join(__dirname, 'public')));

app.post('/api/ask', async (req, res) => {
  const question = typeof req.body?.question === 'string' ? req.body.question.trim() : '';

  if (!question) {
    return res.status(400).json({ error: 'question is required' });
  }
  if (question.length > 1000) {
    return res.status(400).json({ error: 'question is too long (max 1000 characters)' });
  }

  let upstream;
  try {
    upstream = await fetch(`${BACKEND_URL}/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
      timeout: 20000,
    });
  } catch (err) {
    console.error('Failed to reach backend:', err.message);
    return res.status(502).json({ error: 'Could not reach the AI backend service' });
  }

  let data;
  try {
    data = await upstream.json();
  } catch (err) {
    return res.status(502).json({ error: 'Backend returned an invalid response' });
  }

  if (!upstream.ok) {
    // Forward the backend's status/detail as-is so the UI can show it.
    return res.status(upstream.status).json({ error: data.detail || 'Backend error' });
  }

  return res.json(data);
});

app.get('/health', (_req, res) => res.json({ status: 'ok' }));

app.listen(PORT, () => {
  console.log(`Frontend running at http://localhost:${PORT}`);
  console.log(`Proxying /api/ask -> ${BACKEND_URL}/ask`);
});
