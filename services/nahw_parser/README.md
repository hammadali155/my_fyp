# Nahw Parser Sidecar

Interim free-text Nahw parser for Jawhar. Uses CamelParser2.0 (MLE disambiguator + CATiB dependency model) behind a small FastAPI contract so the backend can swap in Farasa later without changing `/nahw/parse`.

## Setup

```bash
cd services/nahw_parser
./setup.sh
```

`setup.sh` creates `.venv`, installs CPU-only PyTorch and dependencies, clones CamelParser2.0 into `vendor/camel_parser`, and downloads the CATiB model only (resumable). The first download can be large and may take several minutes.

## Run

```bash
cd services/nahw_parser
.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8765
```

Health check:

```bash
curl http://127.0.0.1:8765/health
```

Parse:

```bash
curl -X POST http://127.0.0.1:8765/parse \
  -H 'Content-Type: application/json' \
  -d '{"text":"الطلابُ يدرسون"}'
```

## Backend integration

Set in `backend/.env` or environment:

```env
NAHW_PARSER_URL=http://127.0.0.1:8765
NAHW_PARSER_TIMEOUT_SECONDS=15
```

The backend tries corpus-first Nahw. If text is not in the corpus and is not marked Quranic, it calls this sidecar and returns `source: "camelparser2.0"` / machine-parsed tokens. If the sidecar is unreachable, backend returns `503`.

## Notes

- CATiB rows are normalized in `app.py` (`dep_label ---/--/_ -> ROOT`, `pos` from `ud=` feature).
- This is a machine parser, not corpus gold. The frontend labels non-corpus parse results as machine-parsed.
- Replace with Farasa by serving the same `/health` and `/parse` contract and pointing `NAHW_PARSER_URL` at the new service.
