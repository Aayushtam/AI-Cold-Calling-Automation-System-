# Gemini Key-Rotating Generate Server

This small Node.js server exposes a single endpoint POST /generate which forwards a prompt to Google Gemini-like API endpoints using a rotating set of API keys.

Features
- Accepts POST /generate with JSON { "prompt": "..." }
- Rotates through a comma-separated list of 10 (or more) Gemini API keys on rate-limit errors (429 or quota messages)
- Sends an email alert when key #5, #8, or #10 triggers a rate-limit for the first time
- Persists which keys have triggered alerts to `.warned_keys.json` (or custom path)

Quick start
1. Copy `.env.example` to `.env` and fill in values (10 keys, GEMINI_API_URL, SMTP credentials, ALERT_EMAIL_TO).
2. Install deps:

```powershell
npm install
```

3. Start locally:

```powershell
npm start
```

By default the server listens on PORT (3000 default). POST JSON to `http://localhost:3000/generate`.

Payload example (n8n will POST this):

```json
{
  "prompt": "Write me a 4-step LinkedIn cold outreach for a SaaS founder."
}
```

Response
- On success: 200 JSON with { keyIndex, keyUsed, geminiResponse }
- If all keys exhausted: 502 with lastError

n8n Integration
- Use an HTTP Request node in n8n configured as POST to your deployed server's `/generate` URL
- Content-Type: application/json
- Body: raw JSON with { "prompt": "..." }

Deployment notes (Vercel/Cursor)
- This repository is runnable as a simple Node.js app. For Vercel, ensure `start` or serverless functions are configured. The simplest is to deploy as a Node server (Vercel Pro or other providers may require an adapter).
- Cursor supports deploying Node services similarly.

Environment variables
- `GOOGLE_GEMINI_API_KEYS` (required): Comma-separated list of keys (at least 1, ideally 10)
- `GEMINI_API_URL` (required): URL to POST prompts to
- `GEMINI_USE_QUERY_API_KEY` (optional): `true` to send key in ?key= query param
- SMTP-related vars: `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURE`, `SMTP_USER`, `SMTP_PASS`, `ALERT_EMAIL_FROM`, `ALERT_EMAIL_TO`
- `WARNED_KEYS_FILE` (optional): where to persist warned keys; defaults to `.warned_keys.json` in repo root

Caveats
- Serverless platforms like Vercel may not persist files between invocations. If you deploy serverless, set `WARNED_KEYS_FILE` to an external store or use logs to track alerts.
- Make sure your Gemini endpoint matches the JSON shape expected; adjust `api/generate.js` payload accordingly.

If you'd like, I can:
- Add a small test that mocks Gemini responses to validate rotation behavior
- Wire up a simple UI for manual testing

