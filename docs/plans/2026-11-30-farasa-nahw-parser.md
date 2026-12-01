# Farasa Nahw Parser Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add Farasa/ArabicRBGParser as a selectable free-text Nahw parser alongside the existing CamelParser2.0 sidecar, with corpus-first behavior preserved, machine-parsed labeling intact, and a parser picker in the Nahw UI.

**Architecture:** Keep the existing corpus-first `/nahw/parse` flow. For non-corpus free text, the backend routes to the selected parser sidecar (`camelparser2.0` or `farasa`) over the same `POST /parse` + `GET /health` contract, normalizes output into the existing `NahwToken` schema, and returns the actual parser name as `source`. CamelParser2.0 remains the default. A new Farasa sidecar wraps the Java ArabicRBGParser CLI, parses its CoNLL-X output into the same token contract, and runs as a separate service.

**Tech Stack:** FastAPI, Pydantic v2, SQLAlchemy async, httpx, pytest/pytest-asyncio, Kotlin Compose Multiplatform/Ktor/Kotlinx Serialization, Java (ArabicRBGParser + Farasa jars + pretrained model), uv.

**Spec:** `AGENTS.md` (Nahw guardrails, Current State, Known Drift), `docs/specs/TRD.md` (Nahw parser contract, corpus-first, machine-parsed labeling), `docs/specs/PRD.md` (Nahw MVP, accuracy/disclaimer), `docs/plans/2026-11-30-demo-readiness.md` (Task 2 established CamelParser sidecar contract).

## Global Constraints

- Feature branch only (`feat/demo-readiness` or a dedicated branch from it); merge to `master` only after all checks pass; never push without asking.
- Corpus-first Nahw is non-negotiable: verified Quranic/corpus text returns gold annotations with `source: "corpus"` and never calls a machine parser.
- Never invent Quranic references or Quranic text. `is_quranic=true` with no corpus match returns 404, never a parser guess.
- Machine-parsed output is never presented as corpus gold; UI must label it machine-parsed and show the parser name.
- Backend done only when `uv run pytest`, `uv run ruff check`, and `uv run mypy app` pass from `backend/`. Client done only when `./kotlin test` passes from repo root.
- TDD for every production behavior change: failing test first, minimal implementation, verify pass.
- ArabicRBGParser README/license states research-purpose only; non-research use requires contacting QCRI. Do not vendor Farasa jars/model into git; document the constraint and required manual downloads.
- Do not commit parser venvs, cloned repos, downloaded models, jars, or `services/nahw_parser/logs.txt`.

## Review Focus

- Parser selection fails closed: an unknown `parser` value returns 422; it must never silently fall back to a different parser or to corpus-guessing behavior.
- Farasa sidecar unavailable/malformed output returns the same 503/502 classes as CamelParser, with no empty 200 and no partial/corrupt token list.
- Corpus match still wins even when `parser="farasa"` is requested; the selected parser is only used for non-corpus free text.
- The UI picker changes only the request parser field; it must not mark machine-parsed output as verified/corpus.
- CoNLL-X/Farasa dep-label normalization: unknown labels map to `other` and are logged once, never crash the request.

---

### Task 1: Backend Parser Selection Contract

**Files:**
- Modify: `backend/app/core/config.py`
- Modify: `backend/app/schemas/nahw.py`
- Modify: `backend/app/services/nahw_service.py`
- Modify: `backend/app/api/v1/nahw.py`
- Modify: `backend/.env.example`
- Test: `backend/tests/test_nahw_parse.py`

**Interfaces:**
- Consumes: existing `NahwParseRequest(text, is_quranic)`, `NahwService.parse_text(text, is_quranic)`, `settings.nahw_parser_url`, `settings.nahw_parser_timeout_seconds`.
- Produces: `NahwParseRequest.parser: Literal["camelparser2.0", "farasa"] | None = None`; `settings.nahw_default_parser = "camelparser2.0"`; `settings.nahw_farasa_parser_url = "http://localhost:8766"`; `NahwService.parse_text(text, is_quranic=False, parser=None) -> tuple[str, list[NahwToken]]`; selected parser URL/timeout routing with default `camelparser2.0`.

- [ ] **Step 1: Write failing parser-selection tests**

Add to `backend/tests/test_nahw_parse.py`:

```python
class _FakeCamelClient:
    async def __aenter__(self): return self
    async def __aexit__(self, *args): return False
    async def post(self, url: str, json: dict):
        return _FakeResponse({"parser": "camelparser2.0", "tokens": [
            {"surface_form": "كتب", "lemma": "كتب", "pos": "VRB", "dep_label": "ROOT", "head": 0, "features": ""}
        ]})


class _FakeFarasaSelectedClient:
    async def __aenter__(self): return self
    async def __aexit__(self, *args): return False
    async def post(self, url: str, json: dict):
        assert url.endswith("/parse")
        return _FakeResponse({"parser": "farasa", "tokens": [
            {"surface_form": "كتب", "lemma": "كتب", "pos": "V", "dep_label": "ROOT", "head": 0, "features": ""}
        ]})


@pytest.mark.asyncio
async def test_parse_accepts_farasa_parser_selection(client, seed_quran_data, monkeypatch):
    captured = {}
    class Client(_FakeFarasaSelectedClient):
        async def post(self, url, json):
            captured["url"] = url
            return await super().post(url, json)
    monkeypatch.setattr(httpx, "AsyncClient", Client)
    monkeypatch.setattr("app.services.nahw_service.get_settings", lambda: type("S", (), {
        "nahw_parser_url": "http://camel:8765", "nahw_farasa_parser_url": "http://farasa:8766",
        "nahw_parser_timeout_seconds": 30.0, "nahw_default_parser": "camelparser2.0",
    })())
    resp = await client.post("/api/v1/nahw/parse", json={"text": "كتب الطالب", "parser": "farasa"})
    assert resp.status_code == 200
    assert resp.json()["source"] == "farasa"
    assert captured["url"] == "http://farasa:8766/parse"


@pytest.mark.asyncio
async def test_parse_rejects_unknown_parser(client, seed_quran_data):
    resp = await client.post("/api/v1/nahw/parse", json={"text": "كتب الطالب", "parser": "stanza"})
    assert resp.status_code == 422
```

Also add a test that corpus match wins when `parser="farasa"` is requested (sidecar monkeypatched to raise if called).

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/test_nahw_parse.py -k "farasa_parser_selection or unknown_parser" -v`
Expected: FAIL because `NahwParseRequest` has no `parser` field / service signature mismatch.

- [ ] **Step 3: Implement config and schema**

In `backend/app/core/config.py`, add:

```python
nahw_parser_url: str = "http://localhost:8765"
nahw_farasa_parser_url: str = "http://localhost:8766"
nahw_default_parser: str = "camelparser2.0"
nahw_parser_timeout_seconds: float = 30.0
```

In `backend/app/schemas/nahw.py`, add:

```python
from typing import Literal
NahwParserName = Literal["camelparser2.0", "farasa"]

class NahwParseRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)
    is_quranic: bool = False
    parser: NahwParserName | None = None
```

- [ ] **Step 4: Implement service routing and API wiring**

In `backend/app/services/nahw_service.py`:

```python
SUPPORTED_PARSERS = {"camelparser2.0", "farasa"}

def _parser_url(self, parser: str) -> str:
    settings = get_settings()
    if parser == "farasa":
        return settings.nahw_farasa_parser_url
    return settings.nahw_parser_url
```

Change `parse_text` to `async def parse_text(self, text: str, is_quranic: bool = False, parser: str | None = None) -> tuple[str, list[NahwToken]]:`. Resolve `selected = parser or get_settings().nahw_default_parser`; if unsupported raise 422. Keep corpus-first before selecting/routing. Post to `self._parser_url(selected) + "/parse"`.

In `backend/app/api/v1/nahw.py`, pass `req.parser`: `source, tokens = await service.parse_text(req.text, req.is_quranic, req.parser)`.

In `backend/.env.example`, add `NAHW_FARASA_PARSER_URL=http://localhost:8766` and `NAHW_DEFAULT_PARSER=camelparser2.0`.

- [ ] **Step 5: Run focused tests**

Run: `cd backend && uv run pytest tests/test_nahw_parse.py -v`
Expected: PASS, including existing tests (they pass `parser=None`/omitted).

- [ ] **Step 6: Commit**

```bash
git add backend/app/core/config.py backend/app/schemas/nahw.py backend/app/services/nahw_service.py backend/app/api/v1/nahw.py backend/.env.example backend/tests/test_nahw_parse.py
git commit -m "feat: add selectable Nahw parser contract"
```

---

### Task 2: Farasa/RBGParser Label Mapping Hardening

**Files:**
- Modify: `backend/app/services/nahw_mapping.py`
- Test: `backend/tests/test_nahw_roles.py`

**Interfaces:**
- Consumes: dependency label strings from CamelParser CATiB and Farasa/ArabicRBGParser CoNLL-X output.
- Produces: `dep_label_to_role(label)` maps common RBGParser/Farasa labels to existing canonical role keys; unknown labels still return `other` and log once.

- [ ] **Step 1: Write failing mapping tests**

Add to `backend/tests/test_nahw_roles.py`:

```python
@pytest.mark.parametrize(
    ("label", "key"),
    [
        ("SBJ", "subject"),
        ("OBJ", "object"),
        ("---", "root"),
        ("MOD", "modifier"),
        ("IDF", "mudaf_ilayhi"),
        ("TMZ", "specifier"),
        ("TPC", "mubtada"),
        ("PRD", "khabar"),
    ],
)
def test_farasa_rbg_labels_map_to_learner_roles(label: str, key: str):
    assert dep_label_to_role(label).role_key == key
```

Use only labels you confirm from a real Farasa/RBGParser fixture; if a label is unknown, assert it maps to `other` rather than guessing. Add one explicit `test_unknown_farasa_label_maps_to_other`.

- [ ] **Step 2: Run test to verify it fails/passes as expected**

Run: `cd backend && uv run pytest tests/test_nahw_roles.py -v`
Expected: known CATiB labels pass; any unmapped Farasa label fails until added.

- [ ] **Step 3: Implement minimal mapping additions**

In `backend/app/services/nahw_mapping.py`, add only confirmed Farasa/RBGParser dep labels to `_DEP_TO_ROLE` or prefix fallbacks. Do not invent labels. Keep `normalize_dep_label` behavior and unknown->other logging.

- [ ] **Step 4: Run focused tests**

Run: `cd backend && uv run pytest tests/test_nahw_roles.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/nahw_mapping.py backend/tests/test_nahw_roles.py
git commit -m "feat: map Farasa dependency labels to Nahw roles"
```

---

### Task 3: Farasa Sidecar Wrapper Service

**Files:**
- Create: `services/farasa_nahw_parser/app.py`
- Create: `services/farasa_nahw_parser/README.md`
- Create: `services/farasa_nahw_parser/setup.sh`
- Create: `services/farasa_nahw_parser/test_smoke.py`
- Create: `services/farasa_nahw_parser/requirements.txt` (or document uv/pip deps)
- Modify: `.gitignore`
- Test: `services/farasa_nahw_parser/test_smoke.py`

**Interfaces:**
- Consumes: Java CLI `java -jar RBGParserWrapper.jar -i <inputFile> -o <outputFile>` as documented by ArabicRBGParser; input file contains Arabic text (one sentence/line as required by the jar - confirm with a real run).
- Produces: FastAPI service with `GET /health` -> `{status, parser:"farasa", loaded, error}` and `POST /parse` -> `{parser:"farasa", tokens:[{surface_form, lemma, pos, dep_label, head, features, sentence_index}]}`; adapter normalizes CoNLL-X rows to this contract.

- [ ] **Step 1: Capture a real Farasa/RBGParser output fixture before coding the normalizer**

Run the real jar locally once artifacts are installed:

```bash
cd services/farasa_nahw_parser
printf 'الطلاب يدرسون النحو\n' > /tmp/farasa_in.txt
java -jar dist/RBGParserWrapper.jar -i /tmp/farasa_in.txt -o /tmp/farasa_out.txt
cat /tmp/farasa_out.txt
```

Save the observed format as a string constant/fixture in `test_smoke.py`. If output is CoNLL-X, assert columns map as `FORM=row[1], LEMMA=row[2], CPOSTAG=row[3], POSTAG=row[4], FEATS=row[5], HEAD=row[6], DEPREL=row[7]`; confirm with the fixture before hardcoding. If the jar emits a different format, adapt the normalizer to that format and document it in README.

- [ ] **Step 2: Write failing smoke/normalizer tests**

In `services/farasa_nahw_parser/test_smoke.py`:

```python
from app import FarasaParserAdapter

SAMPLE_CONLLX = """1\tالطلاب\tطالب\tNOUN\tNOUN\t_\t2\tSBJ\t_\t_\n2\tيدرسون\tدرس\tVERB\tVERB\t_\t0\tROOT\t_\t_\n3\tالنحو\tنحو\tNOUN\tNOUN\t_\t2\tOBJ\t_\t_\n\n"""


def test_normalize_conllx_rows():
    adapter = FarasaParserAdapter.__new__(FarasaParserAdapter)
    tokens = adapter._tokens_from_conllx(SAMPLE_CONLLX)
    assert tokens[0]["surface_form"] == "الطلاب"
    assert tokens[0]["dep_label"] == "SBJ"
    assert tokens[1]["head"] == 0
    assert tokens[1]["dep_label"] == "ROOT"
```

Add a test that empty/malformed output raises `ParserError`.

- [ ] **Step 3: Run test to verify it fails**

Run: `cd services/farasa_nahw_parser && uv run pytest test_smoke.py -v` (or `python -m pytest` in the service venv once created).
Expected: FAIL because `app.py`/adapter does not exist.

- [ ] **Step 4: Implement the Farasa sidecar**

Create `services/farasa_nahw_parser/app.py` with the same shape as `services/nahw_parser/app.py`:

```python
class ParserError(RuntimeError): ...
class ParseRequest(BaseModel): text: str

class FarasaParserAdapter:
    parser_name = "farasa"
    def __init__(self, jar_path: Path | None = None, java_bin: str = "java", work_dir: Path | None = None): ...
    def _tokens_from_conllx(self, conllx: str) -> list[dict]: ...  # pure, unit-testable
    def parse(self, text: str) -> list[dict]: ...  # writes temp input, runs java -jar ..., reads output, normalizes

def create_app(adapter: FarasaParserAdapter | None = None, warmup: bool = True) -> FastAPI: ...
app = create_app()
```

Implementation notes:
- Use `subprocess.run([java_bin, "-jar", str(jar_path), "-i", str(in_path), "-o", str(out_path)], capture_output=True, text=True, timeout=...)` inside a lock; raise `ParserError` on nonzero exit or missing output.
- Normalize CoNLL-X: skip blank lines as sentence boundaries; set `sentence_index`; parse `HEAD` as int; keep raw `DEPREL`; set `features` from FEATS when not `_`; set `pos` from POSTAG/CPOSTAG.
- `GET /health` reports `loaded`/`error` without crashing. `POST /parse` validates empty/oversized text like CamelParser sidecar (`MAX_TEXT_CHARS = 500`).
- Do not load or call Farasa at import time beyond cheap path setup.

- [ ] **Step 5: Run smoke/normalizer tests**

Run: `cd services/farasa_nahw_parser && uv run pytest test_smoke.py -v`
Expected: PASS for fixture-based normalization tests. Real jar smoke test is skipped unless artifacts/env vars are present.

- [ ] **Step 6: Add setup script, README, gitignore**

`setup.sh` should document/create venv, install FastAPI/uvicorn, and clearly print required manual downloads:

```bash
# Required manual artifacts (research license, not vendored):
# 1. Download FarasaSegmenterJar.jar and FarasaPOSJar.jar into dist/lib/
# 2. Download arabic.model.farasa.107 into src/data/
# 3. Build/download RBGParserWrapper.jar as documented by ArabicRBGParser
```

`README.md` must include: research-only license warning, required artifacts, run command, health/parse curl examples, env vars (`FARASA_JAR_PATH`, `JAVA_BIN`, `FARASA_TIMEOUT_SECONDS`), and the same `/health` + `/parse` contract. Add service artifact paths to `.gitignore` (`services/farasa_nahw_parser/dist/lib/*.jar`, `services/farasa_nahw_parser/src/data/*.model*`, venv/vendor dirs as needed).

- [ ] **Step 7: Commit**

```bash
git add services/farasa_nahw_parser .gitignore
git commit -m "feat: add Farasa Nahw parser sidecar"
```

---

### Task 4: Frontend Parser Picker and DTO

**Files:**
- Modify: `shared/src/data/api/ApiModels.kt`
- Modify: `shared/src/data/api/ApiClient.kt`
- Modify: `shared/src/screens/SarfNahwScreens.kt`
- Test: `./kotlin test` (existing shared tests; add/adjust UI-level tests only if present in project conventions)

**Interfaces:**
- Consumes: `NahwParseRequestDto(text, isQuranic)`, `ApiClient.nahwParse(text, isQuranic)`, `NahwParseResponseDto(source, tokens)`.
- Produces: `NahwParseRequestDto(text, isQuranic=false, parser:String?=null)`; `ApiClient.nahwParse(text, isQuranic=false, parser:String?=null)`; Nahw input screen exposes parser picker with options `CamelParser 2.0` (`camelparser2.0`) and `Farasa` (`farasa`), default `camelparser2.0`; result label shows parser name from response.

- [ ] **Step 1: Update DTO and client**

In `shared/src/data/api/ApiModels.kt`:

```kotlin
@Serializable
data class NahwParseRequestDto(
    val text: String,
    val is_quranic: Boolean = false,
    val parser: String? = null,
)
```

In `shared/src/data/api/ApiClient.kt`:

```kotlin
suspend fun ApiClient.nahwParse(
    text: String,
    isQuranic: Boolean = false,
    parser: String? = null,
): NahwParseResponseDto =
    http.post("$currentBaseUrl/api/v1/nahw/parse") {
        contentType(ContentType.Application.Json)
        setBody(NahwParseRequestDto(text, isQuranic, parser))
    }.body()
```

- [ ] **Step 2: Add parser picker state in Nahw input screen**

In `shared/src/screens/SarfNahwScreens.kt`, add local state near `NahwInputScreen`:

```kotlin
var selectedParser by remember { mutableStateOf("camelparser2.0") }
```

Render a small two-option control (segmented/chip row matching existing design primitives) before the parse action: `CamelParser 2.0` and `Farasa`. Pass `parser = selectedParser` to `api.nahwParse(...)`.

- [ ] **Step 3: Show actual parser in result labeling**

Ensure `NahwResultScreen`/result header uses `response.source`:
- `corpus` -> "Verified corpus annotation"
- anything else -> "Machine-parsed by <source> — may contain errors" (humanize `camelparser2.0`/`farasa` for display, keep raw source in advanced/details if useful).

Do not add a "verified" style for Farasa/CamelParser output.

- [ ] **Step 4: Run client tests**

Run: `./kotlin test`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add shared/src/data/api/ApiModels.kt shared/src/data/api/ApiClient.kt shared/src/screens/SarfNahwScreens.kt
git commit -m "feat: add Nahw parser picker for CamelParser and Farasa"
```

---

### Task 5: Docs, Verification, and Remaining-Phase Report

**Files:**
- Modify: `AGENTS.md`
- Modify: `docs/specs/TRD.md` (Nahw parser section only, if needed)
- Modify: `services/nahw_parser/README.md` (cross-link Farasa option)
- Modify: `backend/.env.example` (if not done in Task 1)
- Modify: `.superpowers/sdd/2026-11-30-demo-readiness/progress.md` (local, git-ignored; update only if useful)

**Interfaces:**
- Produces: documented dual-parser setup; AGENTS Current State no longer describes Farasa as missing once implemented; remaining phases clearly reported to user.

- [ ] **Step 1: Update docs**

Document in `AGENTS.md` Current State / Not done:
- Add Farasa sidecar as available parser option when implemented; keep corpus-first and machine-parsed labeling.
- Keep "Nahw role accuracy evaluation" and Farasa quality hardening/evaluation as follow-up if not measured.
- Update Nahw parse description to mention `parser` request field and both supported parser names.

Update TRD Nahw contract only where it currently names CamelParser2.0 as the only interim parser; keep the `/health` + `/parse` contract and machine-parsed labeling rules.

- [ ] **Step 2: Run full verification**

Run from `backend/`:

```bash
uv run pytest
uv run ruff check
uv run mypy app
```

Run from repo root:

```bash
./kotlin test
```

Expected: all pass. If Farasa jar smoke test cannot run in CI/local environment because artifacts are absent, keep it skipped with a clear reason; do not fake a passing integration claim.

- [ ] **Step 3: Manual demo smoke**

With CamelParser sidecar running, verify:
- `POST /api/v1/nahw/parse` with `{"text":"الطلاب يدرسون","parser":"camelparser2.0"}` returns machine-parsed source.
- With Farasa sidecar running, same request with `"parser":"farasa"` returns `source:"farasa"` or the sidecar-reported name.
- A known corpus verse still returns `source:"corpus"` even if `parser` is supplied.
- UI picker switches parser and labels result as machine-parsed.

- [ ] **Step 4: Commit docs**

```bash
git add AGENTS.md docs/specs/TRD.md services/nahw_parser/README.md backend/.env.example
git commit -m "docs: document dual Nahw parser options"
```

- [ ] **Step 5: Report remaining phases**

In the final handoff, report remaining phases after this work:

- Nahw role-accuracy evaluation against gold/corpus data (and Farasa-vs-CamelParser quality comparison).
- Gamification.
- Admin/CMS.
- Notifications.
- Redis caching and rate limiting.
- SRS deferrals: audio, suspend/undo, daily caps, retention evaluation, offline cache.
- Merge `feat/demo-readiness` to `master` only after checks pass and user approval; never push without asking.

## Execution Handoff

Plan complete and saved to `docs/plans/2026-11-30-farasa-nahw-parser.md`. Please review the plan. Does it capture what you want?

If you want me to implement it now, say “execute the plan” (or pick a task), and I’ll use the executing-plans workflow task-by-task in this session. If you prefer subagent-driven execution, say so explicitly and I’ll switch to that workflow. I won’t merge or push without asking.