# Demo Readiness Implementation Plan

## Context

Supervisor evaluation is in ~2 days. Sarf, Nahw, learning path and decks must be demo-ready. Sarf and Nahw currently expose raw codes and mock data. Free-text Nahw returns 503 because the parser sidecar is absent; Farasa's dependency jar is no longer publicly downloadable, so CamelParser2.0 (MIT) is the approved interim parser behind the existing `/parse` contract. Quranic text keeps using gold corpus annotations first.

Spec authority: `docs/specs/PRD.md`, `docs/specs/TRD.md`, `docs/specs/UI-UX-Design.md`, `docs/decisions/srs-design.md`, and `AGENTS.md` guardrails. Never invent Quranic references or corpus text. Generated conjugation tables must be labelled "Generated grammar table — not corpus-verified".

## Global Constraints

- Feature branch only; merge to `master` after all checks pass; never push without asking.
- Backend checks: `uv run pytest`, `uv run ruff check`, `uv run mypy app` from `backend/`.
- Client check: `./kotlin test` from repo root.
- TDD for every production change: failing test first, then minimal implementation.
- Corpus-first Nahw: verified verses never go to the machine parser.
- Do not commit parser venv, cloned source or downloaded models.

## Task 1: CamelParser2.0 sidecar and smoke test

Goal: a working `services/nahw_parser` FastAPI sidecar with `POST /parse` and `GET /health`, backed by CamelParser2.0 (MLE disambiguator, CATiB model).

Files: `services/nahw_parser/app.py`, `services/nahw_parser/setup.sh`, `services/nahw_parser/README.md`, `services/nahw_parser/test_smoke.py`, `.gitignore`.

Steps:
1. Write `setup.sh`: create Python 3.11 venv with uv, clone `CAMeL-Lab/camel_parser` at a pinned commit, install requirements, install morphology DB `morphology-db-msa-r13`, download CATiB model.
2. Write a failing smoke test that imports the sidecar parser adapter and parses `الطلابُ يدرسون`, expecting tokens plus a dependency label.
3. Run the smoke test; confirm it fails because the adapter does not exist.
4. Implement `app.py` with a lazily-loaded, lock-protected parser adapter; `POST /parse` returns `{parser, tokens:[{surface_form, lemma, pos, dep_label, head, features}]}`; `GET /health`.
5. Install and run the real parser. If CamelParser cannot fit in memory, record a ruling and fall back to Stanza Arabic; keep the same contract.
6. Run the smoke test and a live `curl` against the sidecar. Expected: `الطلاب` labelled subject, `يدرسون` labelled root/verb, health ok.

Commit: `feat: add CamelParser Nahw sidecar`.

## Task 2: Backend parser integration and CATiB mapping

Goal: backend calls `NAHW_PARSER_URL`, maps CATiB labels to learner roles, and carries `pos_tag`/`lemma`.

Files: `backend/app/core/config.py`, `backend/.env.example`, `backend/app/services/nahw_service.py`, `backend/app/services/nahw_mapping.py`, `backend/app/schemas/nahw.py`, `backend/tests/test_nahw_parse.py`, `backend/tests/test_nahw_roles.py`.

Steps:
1. Write failing tests: parser payload maps to `source: "camelparser2.0"` tokens with lemma/pos; unreachable parser → 503; malformed → 502; corpus match still wins; CATiB `SBJ`/`OBJ`/`PRD`/`TPC`/`MOD`/`ADV`/`CIRC`/`APP`/`PRT`/`CONJ`/`NEG`/`SUB`/`ROOT` roles.
2. Run tests; confirm failures.
3. Rename config to `nahw_parser_url`/`nahw_parser_timeout_seconds`; update service, env example, docs references.
4. Extend token schema with optional `pos_tag`, `lemma`, `features`; map CATiB labels; keep EQTB labels intact.
5. Run the focused tests, then full backend suite. Expected: new tests pass, old Nahw tests still pass.

Commit: `feat: integrate Nahw parser sidecar and CATiB roles`.

## Task 3: Sarf conjugation engine and learner-friendly analysis

Goal: full generated conjugation table for sound and weak roots, Forms I–X, active/passive, past/present/imperative, plus `pos_label`, derived pattern and feature labels.

Files: `backend/app/services/conjugation_service.py`, `backend/app/services/morphology_service.py`, `backend/app/schemas/morphology.py`, `backend/app/api/v1/morphology.py`, `backend/tests/test_conjugation_service.py`, `backend/tests/test_morphology.py`.

Steps:
1. Write failing tests for known cells: `كتب` Form I past/present/imperative active/passive; `وعد` assimilated; `قال` hollow; `دعا`/`رمى` defective; `رد` doubled; `أخذ` hamzated. Assert unsupported combinations return `supported: false` with a reason.
2. Write failing tests for `pos_label`, derived pattern, and feature labels in the analyze response.
3. Implement root classification and paradigm generation from standard Classical Arabic rules. Mark every generated table `verified: false` with the required label.
4. Wire `POST /morphology/conjugate` to the new full table while keeping the existing response shape compatible; add labels to analyze.
5. Run focused tests then full backend suite. Expected: all green; no `_` pattern survives.

Commit: `feat: full Sarf conjugation and learner labels`.

## Task 4: Frontend Sarf screen

Goal: Sarf result and conjugation screens use real API data and learner labels.

Files: `shared/src/data/api/ApiModels.kt`, `shared/src/data/api/ApiClient.kt`, `shared/src/screens/SarfNahwScreens.kt`, shared helper file for `posLabel()`.

Steps:
1. Add DTO fields for the full conjugation table, pattern, pos label, feature labels.
2. Add one shared `posLabel()` helper and use it in Sarf, Word Family, Quran word popup and flashcards.
3. Make `ConjugationScreen` accept the analysed root from navigation and render every returned cell; changing tense/voice/form must re-render the whole table. Show the generated-table disclaimer.
4. Show feature chips, POS label, pattern and form name on the Sarf result.
5. Run `./kotlin test` and `./kotlin build -m desktopApp`. Expected: green.

Commit: `feat: wire Sarf UI to full conjugation API`.

## Task 5: Nahw learner UI

Goal: learner-friendly roles, i'rab explanations, machine-parser badge, corpus examples.

Files: `shared/src/screens/SarfNahwScreens.kt`, `shared/src/data/api/ApiModels.kt`.

Steps:
1. Add role explanation map: subject/object/mubtada/khabar/na'at/hal/etc. with one-line English and Arabic.
2. Render i'rab as "Nominative (مرفوع)" etc.; keep raw labels under "Advanced details".
3. Show "Verified corpus annotation" for `source=corpus` and "Machine-parsed — may contain errors" otherwise.
4. Keep the free-text input; show a clear parser-unavailable message while corpus examples stay usable.
5. Run `./kotlin test`. Expected: green.

Commit: `feat: learner-friendly Nahw UI`.

## Task 6: Learning path API client and screens

Goal: `LearnPathScreen` and `LessonScreen` use real `/path/*` data instead of mocks.

Files: `shared/src/data/api/ApiModels.kt`, `shared/src/data/api/ApiClient.kt`, `shared/src/screens/HomeLearnScreens.kt`, `shared/src/nav/Nav.kt`, `shared/src/screens/Screens.kt`.

Steps:
1. Add serializable DTOs for plan, lessons, lesson detail, quiz start/submit, progress, completion.
2. Add client functions `pathPlan`, `pathLessons`, `pathLesson`, `pathComplete`, `pathStartQuiz`, `pathSubmitQuiz`, `pathProgress`.
3. Wire `LearnPathScreen` with loading/error/guest states, real statuses/counts/next lesson.
4. Wire `LessonScreen` to load a lesson by navigation arg, run the backend quiz, submit, show explanations/score, complete the lesson.
5. Run `./kotlin test`. Expected: green.

Commit: `feat: wire learning path UI to backend`.

## Task 7: Deck detail, deck-scoped review and UI

Goal: decks behave as real modules: list cards, create/delete, add words, review only that deck.

Files: `backend/app/api/v1/decks.py`, `backend/app/services/deck_service.py`, `backend/app/services/srs_service.py`, `backend/app/schemas/deck.py`, `backend/tests/test_decks.py`, `backend/tests/test_srs.py`, frontend deck screens and API client.

Steps:
1. Write failing backend tests for `GET /decks/{id}` (owner-scoped, 404 otherwise) and `GET /srs/due?deck_id=` (only that deck's cards).
2. Implement service/router/schema changes; run focused tests.
3. Add DTOs/client functions: deck detail, deck due queue.
4. Add deck detail screen with cards, delete deck, review-this-deck; add "Add to deck" from Sarf result and Quran word popup; register destination.
5. Run backend checks and `./kotlin test`. Expected: green.

Commit: `feat: deck detail and deck-scoped review`.

## Task 8: End-to-end verification and documentation

Goal: prove the demo path works and record it.

Steps:
1. Start sidecar, backend and desktop app. Log in as `demo@jawhar.app` / `JawharDemo123!`.
2. Verify: Sarf analyse → full conjugation table; Nahw free text → machine parse labelled; Nahw verse → corpus parse; path lesson → quiz → completion; deck create → add word → deck review.
3. Run `uv run pytest`, `uv run ruff check`, `uv run mypy app`, `./kotlin test`.
4. Update `AGENTS.md` Current State, `docs/specs/TRD.md` parser section and sidecar README with exact start commands.
5. Commit docs. Merge to `master` only after all checks pass.

Commit: `docs: record demo-readiness changes`.

## Review Focus

- Parser failure modes: unreachable, malformed, empty, oversized, non-Arabic input.
- Corpus-first precedence and no fabricated references.
- Conjugation correctness for weak/hamzated/doubled roots and unsupported combinations.
- User scoping on deck detail and deck-scoped due queue.
- No raw POS/dep codes in the default learner UI.
