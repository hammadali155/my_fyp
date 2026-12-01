# Nahw Parser Sidecar

Interim free-text Nahw parser for Jawhar. Uses CamelParser2.0 (MLE disambiguator + CATiB dependency model) behind a small FastAPI contract. Farasa/ArabicRBGParser is also available as a selectable alternative sidecar at `services/farasa_nahw_parser/` behind the same `/health` + `/parse` contract.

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
NAHW_FARASA_PARSER_URL=http://127.0.0.1:8766
NAHW_DEFAULT_PARSER=camelparser2.0
NAHW_PARSER_TIMEOUT_SECONDS=120
```

The backend tries corpus-first Nahw. If text is not in the corpus and is not marked Quranic, it routes `POST /nahw/parse` to the selected parser (`parser`: `camelparser2.0` or `farasa`; default `NAHW_DEFAULT_PARSER`) and returns machine-parsed tokens labeled by parser name. If the selected sidecar is unreachable, backend returns `503`; a timeout returns `504`; malformed/empty payload returns `502`.

## Notes

- The dependency parser is loaded once during startup and reused for every request; `/health` reports `loaded:true` only after that model is ready.
- CATiB rows are normalized in `app.py` (`dep_label ---/--/_ -> ROOT`, `pos` from `ud=` feature).
- This is a machine parser, not corpus gold. The frontend labels non-corpus parse results as machine-parsed with the parser name.
- For Farasa, run `services/farasa_nahw_parser/` (see its README for QCRI research-only license and manual artifact requirements) and select `"parser":"farasa"` from the backend/UI.
