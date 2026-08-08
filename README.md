# Translation API

A minimal FastAPI REST API that translates English text into one or more target languages and returns JSON.

```
Client → FastAPI → MyMemory Translation API → FastAPI → JSON
```

No frontend, database, authentication, or translation history.

## Selected translation API

**[MyMemory Translation API](https://mymemory.translated.net/doc/spec.php)**

### Why this was selected

| Criterion | MyMemory |
|-----------|----------|
| Free without a paid plan | Yes |
| Credit card | Not required |
| Signup / API key | Not required (optional email for higher limits) |
| Simple REST API | Yes (`GET /get`) |
| English → Hindi and many other languages | Yes (including `hi`, `mr`, `gu`, and more) |
| Reasonable free limits | 5,000–50,000 characters/day |
| No complicated cloud infra | Uses a public HTTP endpoint |

**Alternatives considered**

- **LibreTranslate (official hosted)** — public instance requires a paid API key.
- **LibreTranslate (self-hosted)** — free, but adds hosting/infra this project intentionally avoids.
- **DeepL API Free** — no longer available to new subscribers; paid plans require a card.
- **Google Cloud / Azure / AWS Translate** — capable, but paid cloud services.

### Current free limits (MyMemory)

| Mode | Daily limit |
|------|-------------|
| Anonymous (no email) | **5,000 characters/day** (per IP) |
| Email via `de` parameter | **50,000 characters/day** |
| Per-request text (`q`) | **Max 500 bytes** |

Source: [MyMemory usage limits](https://mymemory.translated.net/doc/usagelimits.php)

### Supported languages

MyMemory accepts ISO language codes (and language-region codes such as `zh-CN`) in `langpair`. Common examples:

| Code | Language |
|------|----------|
| `hi` | Hindi |
| `mr` | Marathi |
| `gu` | Gujarati |
| `es` | Spanish |
| `fr` | French |
| `de` | German |
| `it` | Italian |
| `pt` | Portuguese |
| `ru` | Russian |
| `ja` | Japanese |
| `ko` | Korean |
| `zh-CN` | Chinese (Simplified) |
| `ar` | Arabic |
| `bn` | Bengali |
| `ta` | Tamil |
| `te` | Telugu |

This API forwards any well-formed language code to MyMemory; unsupported pairs fail gracefully with a clean error.

### API key / signup

No API key is required.

Optional: set `TRANSLATION_API_EMAIL` to a contact email. MyMemory uses it as the `de` parameter and raises the free daily limit from 5,000 to 50,000 characters. No credit card and no formal signup flow.

## Environment variables

Copy `.env.example` to `.env` and adjust as needed:

| Variable | Required | Description |
|----------|----------|-------------|
| `TRANSLATION_API_EMAIL` | No | Contact email for higher MyMemory limits |
| `TRANSLATION_API_URL` | No | Defaults to `https://api.mymemory.translated.net/get` |
| `TRANSLATION_TIMEOUT_SECONDS` | No | Provider timeout (default `10`) |
| `MAX_TEXT_LENGTH` | No | Max characters for `text` (default `500`) |
| `PORT` | No | Listen port (default `8080`; Cloud Run sets this) |

Never commit `.env`. Never hardcode credentials.

## Local setup

```bash
python -m venv .venv

# Windows (Git Bash / bash)
source .venv/Scripts/activate

# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

## Run the API

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

Or:

```bash
python -m app.main
```

Health check:

```bash
curl http://localhost:8080/health
```

```json
{"status":"ok"}
```

## Example: translate

```bash
curl -X POST http://localhost:8080/translate \
  -H "Content-Type: application/json" \
  -d "{\"text\":\"Hello, how are you?\",\"target_languages\":[\"hi\",\"mr\",\"gu\"]}"
```

Example response:

```json
{
  "source_language": "en",
  "translations": {
    "hi": "हैलो, आप कैसे हैं?",
    "mr": "नमस्कार, तुम्ही कसे आहात?",
    "gu": "નમસ્તે, તમે કેમ છો?"
  }
}
```

Single language:

```bash
curl -X POST http://localhost:8080/translate \
  -H "Content-Type: application/json" \
  -d "{\"text\":\"Welcome to our website\",\"target_languages\":[\"hi\"]}"
```

## Endpoints

### `GET /health`

```json
{"status":"ok"}
```

### `POST /translate`

Request:

```json
{
  "text": "Hello, how are you?",
  "target_languages": ["hi", "mr", "gu"]
}
```

Response:

```json
{
  "source_language": "en",
  "translations": {
    "hi": "...",
    "mr": "...",
    "gu": "..."
  }
}
```

Validation includes: required/non-empty `text`, required non-empty `target_languages`, language-code format, and size limits. Provider timeouts, rate limits, and failures return clean JSON errors without leaking raw upstream details.

## Cloud Run deployment

1. Build and push an image (replace `PROJECT_ID` / region):

```bash
gcloud builds submit --tag gcr.io/PROJECT_ID/translation-api
```

2. Deploy:

```bash
gcloud run deploy translation-api \
  --image gcr.io/PROJECT_ID/translation-api \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --port 8080 \
  --set-env-vars TRANSLATION_API_EMAIL=you@example.com
```

The container listens on `0.0.0.0:$PORT` via Uvicorn, as required by Cloud Run.

## Project structure

```
app/
  main.py          # FastAPI routes
  models.py        # Request/response models + validation
  translation.py   # MyMemory provider (swappable)
requirements.txt
.env.example
Dockerfile
README.md
```
