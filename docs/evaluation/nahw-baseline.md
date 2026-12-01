# Nahw role-accuracy baseline

Status recorded 2026-11-30. The fixed sample definition, exclusions and held-out policy are in `docs/evaluation/nahw-evaluation-set.md`.

| Parser | Status |
| --- | --- |
| CamelParser2.0 (MLE + CATiB) | **NOT MEASURED — baseline not rerun after the 2026-12-01 sidecar fix; fake-adapter validation only** |
| Farasa / ArabicRBGParser | **NOT MEASURED — real QCRI artifacts absent** |

No accuracy numbers are claimed. No real scoring stdout or disagreement CSV was produced, so none is checked in.

## Sidecar timeout root cause (fixed 2026-12-01)

The vendored `dependency_parser/biaff_parser.py::parse` called `Parser.load(parse_model)` on every `/parse` request, reloading the BERT/CATiB model each time. Measured parses took 26–79s while the backend aborted at 30s; the frontend reported a timeout/unreachable error. The sidecar now loads the SuPar parser once at startup and reuses it, and `/health` reports `loaded:true` only after that initialization completes. The backend timeout is 120s and an actual parser timeout returns `504` instead of the misleading `503`. After the fix, the same machine measured 18.7s for the first request after restart and 6.4s for the next (a 16-token sentence took 5.8s). The 1000-verse baseline has not been rerun.

## Protocol (for a rerun with a working sidecar)

- Gold: read-only `/home/madi/my_fyp/backend/jawhar.db`; `verses` + `surahs` for references, `words` joined to `nahw_annotations` by `word_id` for role, `dep_type`, head and `irab`.
- Sample: seeded verse sample (seed **42**, **1000** verses requested), default `--split all`; one sidecar `/parse` call per verse. `--dry-run` validates every reference/position/head before any network call.
- Predictions go directly to the parser sidecar: `http://localhost:8765/parse` for CamelParser2.0, `http://localhost:8766/parse` for Farasa. `/api/v1/nahw/parse` is deliberately **never** called for evaluation: it is corpus-first and would return the gold annotations.
- Metrics: canonical `role_key` agreement (`nahw_service.role_info` vs `nahw_mapping.dep_label_to_role`), raw `dep_label` agreement (normalised string equality), head agreement as `(head_surah_number, head_ayah_number, head_index)` with `-1`/`0` sentinels, and `irab` agreement when the parser emits `irab` (the current sidecars do not, so it is reported as not measured). Skipped gold tokens, extra parser tokens, surface mismatches and disagreement rows are reported separately.
- Outputs: per-token CSV at `--out` (default `docs/evaluation/nahw-token-errors.csv`) and a Markdown + JSON run report under `--out-dir` (default `docs/evaluation/nahw-runs/`).

Exact requested baseline command (from `backend/`):

```bash
uv run python ../scripts/evaluate_nahw.py --parser camelparser2.0 --sample 1000 --seed 42 \
  --db /home/madi/my_fyp/backend/jawhar.db
```

Validation-only command (no network):

```bash
uv run python ../scripts/evaluate_nahw.py --dry-run --sample 1000 --seed 42 \
  --db /home/madi/my_fyp/backend/jawhar.db
```

## What was actually attempted

1. `services/nahw_parser` was started from this worktree with its `vendor/` and `.venv/` symlinked to the installed main-repo sidecar environment (both git-ignored/untracked). `GET /health` returned `{"status":"ok","parser":"camelparser2.0","loaded":true,"error":null}`.
2. A direct sanity `POST /parse` using the stored text of 1:1 returned 5 CATiB tokens and completed in ~14 s. This is a live-sidecar smoke check, **not** a baseline measurement and no scores were computed from it.
3. The exact seeded sample was dry-run validated successfully (`--sample 1000 --seed 42`; also `--sample 5 --max-chars 100` for a resource-constrained retry).
4. A reduced real run (`--sample 30 --seed 42`) failed with `httpx.ReadTimeout` on the first sampled verse (2:203) after the default 30 s sidecar timeout. The harness added `--timeout` and failed closed with the same clear error rather than returning partial scores.
5. A smaller run (`--sample 10 --seed 42`) with a 300 s per-call timeout also timed out on its first verse; a subsequent short-verse parse timed out at 300 s. Free memory was ~200–280 MB while unrelated Kotlin/Java processes held most of the 3.9 GB machine, so the sidecar was effectively unusable for a 1000-verse run.
6. The sidecar was restarted, but the constrained retry (`--sample 5 --seed 42 --max-chars 100`) was started before it was accepting connections and failed closed with `Connection refused`. No further attempts were made.

Because no scoring run reached completion, no stdout/CSV artifacts are saved. Rerun the exact command on a machine with enough memory for CamelParser2.0's BERT + Java models; keep the sidecar on `127.0.0.1:8765` and record the generated CSV and run report alongside these notes.

## Fake-adapter validation

`backend/tests/test_evaluate_nahw.py` (12 tests) exercises the harness without a real parser using `httpx.MockTransport`:

- token alignment reports 2 pairs plus an explicit skip when 3 gold tokens meet 2 parser tokens, and reports extra parser tokens separately;
- `Subj`/`SBJ`/`IDF` dep labels map to the same canonical `role_key` as their gold Arabic roles while raw dep-label agreement is scored independently;
- head `-1`/`0` sentinels are compared exactly, and positive heads compare `(surah, ayah, index)`;
- dry-run validates a seeded sample against a temporary corpus and rejects a tampered `token_index`; `--max-chars` shrinks the pool;
- unreachable and malformed sidecars raise an `EvaluationError` (fail closed);
- the evaluator posts only to `/parse` — never to `/api/v1/nahw/parse`.

These tests validate the scoring and safety properties, not parser accuracy.

## Farasa

`services/farasa_nahw_parser/` implements the same `/health` + `/parse` contract, but the QCRI jars/models are research-only and are not vendored in this repository. No real Farasa run was attempted; install the artifacts manually, start the sidecar on port 8766, then rerun with `--parser farasa`.
