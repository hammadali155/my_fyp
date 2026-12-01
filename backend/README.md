# Jawhar backend

FastAPI + SQLAlchemy async service. See `../AGENTS.md` for commands; from
`backend/`: `uv sync`, `uv run alembic upgrade head`, `uv run fastapi dev app/main.py`.

## Nahw parser sidecar

Machine parsing for non-corpus text needs a local sidecar (corpus-first is
preserved; machine output is labelled with the parser name and never presented
as corpus gold). Start CamelParser2.0 from the repo root:

```bash
./scripts/run_nahw_sidecar.sh   # http://127.0.0.1:8765
```

`GET /api/v1/nahw/parsers` reports live availability for `camelparser2.0` and
`farasa` (1.5s probe, 30s cache). `farasa` is `available: false` when its QCRI
jar/models are absent; `POST /nahw/parse` then returns 503. Farasa is
research-only; its jar is not vendored. Default parser is `NAHW_DEFAULT_PARSER`
(`camelparser2.0`).

## Quran metadata (Juz / hizb / page)

Juz, hizb and page boundaries are embedded in `app/db/quran_metadata.py`
(from Tanzil `quran-data.xml`, CC BY 3.0; see `../NOTICE`). Regenerate with a
local copy (no network at runtime):

```bash
uv run python ../scripts/generate_quran_metadata.py ../data/corpus/quran-data.xml
```

Backfill `verses.juz_number/hizb_number/page_number` (idempotent; rerun shows
zero changes; dry-run available):

```bash
uv run python ../scripts/backfill_quran_metadata.py --dry-run
uv run python ../scripts/backfill_quran_metadata.py
```

`GET /api/v1/quran/juz` returns the 30 Juz with start/end verse and live verse
counts; `GET /api/v1/quran/verses?juz_number=N` pages within a Juz.

## Starter deck

`POST /api/v1/decks/starter` (auth) provisions an idempotent "Starter Deck" of
up to `STARTER_DECK_SIZE` (50) corpus-backed vocabulary cards built from the
most frequent roots; a second call returns the same deck with no duplicates.

## AI tutor

`GEMINI_API_KEY` in `.env` enables `/api/v1/tutor/*`; without it the tutor
returns 503 with a clear message. `GEMINI_MODEL` defaults to
`gemini-3.5-flash-lite` (1,048,576 input / 65,536 output tokens); the retired
2.x models are rejected for new API keys. Free-tier keys can return 429/503:
the client retries transient API and transport errors (including google-genai's
`httpx2` errors), then the API returns 503 and the UI offers a retry. Past chats resume: `GET /api/v1/tutor/sessions`
and `GET /api/v1/tutor/sessions/{id}` (own session only, 404 otherwise, ordered
messages); `DELETE /api/v1/tutor/sessions/{id}` removes one. `POST
/api/v1/tutor/chat` (and `/chat/stream`) keep citations grounded in the corpus.
