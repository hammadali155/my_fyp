# Demo Fixes Implementation Plan

## Context

Post-integration demo pass. Nahw cannot parse free text because the sidecars are not running, the result screen has no dependency tree, Quran Juz/Bookmarks are empty and reader actions are dead, Home cards are hardcoded, the Tutor composer does not send, and normal users have no SRS deck.

Spec authority: `docs/specs/PRD.md`, `docs/specs/TRD.md`, `docs/specs/BackendSchema.md`, `docs/specs/UI-UX-Design.md`, `AGENTS.md`. Quranic text is never edited or generated. Machine parses are labelled and never presented as corpus gold. No accuracy numbers are claimed.

## Global Constraints

- Work on `master` in the existing worktree per the user's instruction. Do not commit or push unless explicitly asked.
- Backend checks from `backend/`: `uv run pytest`, `uv run ruff check`, `uv run mypy app`, `uv run alembic check`.
- Client checks from repo root: `./kotlin test`, `./kotlin build`.
- TDD for backend logic and pure Kotlin logic. Compose wiring is verified by build plus a real API smoke test.
- Juz/page/hizb data comes only from Tanzil `quran-data.xml` metadata (CC BY 3.0); no hand-written Quranic data.
- Farasa stays unavailable until QCRI artifacts are installed; the UI must say so.

## Task 1: Nahw sidecar runner and parser availability

Goal: start CamelParser2.0 with one script and let the client know Farasa is unavailable before submit.

Files: `scripts/run_nahw_sidecar.sh`, `backend/app/services/nahw_service.py`, `backend/app/schemas/nahw.py`, `backend/app/api/v1/nahw.py`, `backend/tests/test_nahw_parsers.py`, `shared/src/data/api/ApiModels.kt`, `shared/src/data/api/ApiClient.kt`, `shared/src/screens/SarfNahwScreens.kt`.

Steps:
1. Write `backend/tests/test_nahw_parsers.py`: monkeypatch the probe so camel is available and farasa is not; assert `GET /api/v1/nahw/parsers` returns both with `available` and `detail`. Run it; expect 404.
2. Add `NahwParserInfo`/`NahwParsersResponse` schemas, an injectable probe with a 1.5s timeout and short TTL cache, and the route. Run the test; expect pass.
3. Add `scripts/run_nahw_sidecar.sh` (executable) that starts `services/nahw_parser` on `127.0.0.1:8765` and waits for `loaded:true`.
4. Start the sidecar and `curl` the real endpoint; expect camel `available: true`, farasa `available: false`.
5. Add the client DTO/function; disable unavailable parser options in `NahwInputScreen` and show the reason.

## Task 2: Nahw dependency forest (pure, tested)

Goal: turn flat tokens into sentence trees without touching the API.

Files: `shared/src/nahw/NahwTree.kt`, `shared/test/NahwTreeTest.kt`.

Steps:
1. Write failing tests: parent/child nesting, two sentences, corpus sentence-root sentinel `-1`, corpus elided head `0`, cross-verse head chip, cycle guard, orphan head attached to the sentence root.
2. Run `./kotlin test`; expect unresolved reference.
3. Implement `buildNahwForest(tokens)` returning sentences of nodes with children, cross-verse markers and stable sibling order.
4. Run `./kotlin test`; expect pass.

## Task 3: Nahw tree UI and corpus analyse

Goal: render the forest on `NahwResultScreen` for machine and corpus parses, and make the reader analyse the selected ayah.

Files: `shared/src/screens/SarfNahwScreens.kt`, `shared/src/screens/QuranScreens.kt`, `shared/src/nav/RouteState.kt`.

Steps:
1. Introduce one display arg (`source`, `tokens`, `surah`, `ayah`, `hasAnnotations`, `message`) built from either parse response.
2. Render the tree above the token list: indentation, role colour, cross-verse chip, sentence headers, legend, machine-parser badge; tapping a node opens the existing word sheet.
3. Reader: keep the selected ayah in `ReaderState`; the CTA loads `nahwVerse(surah, ayah)` and navigates with real tokens; remove the hardcoded `Ayah 1`.
4. Run `./kotlin build`; manual check of a corpus verse and of `الطلابُ يدرسون في المكتبة`.

## Task 4: Quran metadata, Juz endpoint and bookmark fields

Goal: fill `verses.juz_number/hizb_number/page_number` from Tanzil metadata and expose Juz summaries.

Files: `backend/app/db/quran_metadata.py`, `backend/app/services/quran_metadata.py`, `backend/app/services/quran_service.py`, `backend/app/api/v1/quran.py`, `backend/app/schemas/quran.py`, `backend/app/schemas/bookmark.py`, `backend/app/services/bookmark_service.py`, `scripts/generate_quran_metadata.py`, `scripts/backfill_quran_metadata.py`, `scripts/ingest_quran.py`, `backend/tests/test_quran_metadata.py`, `backend/tests/test_quran_juz.py`, `backend/tests/test_bookmarks.py`.

Steps:
1. Write failing tests for boundary mapping (`1:1` juz 1 page 1 hizb 1, `2:142` juz 2, `2:253` juz 3, `78:1` juz 30, `112:1` page 604) and for `GET /quran/juz` returning 30 ordered entries with live verse counts.
2. Run; expect import/404 failures.
3. Generate `quran_metadata.py` from Tanzil `quran-data.xml` (30 juz, 604 pages, 240 quarters), implement ordered assignment with validation, add `list_juz` and the route.
4. Write and run the idempotent backfill; validate 6,236/6,236 verses covered, 30 juz, 604 pages; rerun shows zero changes. Integrate the same assignment into `ingest_quran.py` for fresh ingests.
5. Extend `BookmarkResponse` with verse text/translation and update its tests.
6. Run the focused tests, then the backend suite.

## Task 5: Quran tabs and reader

Goal: Surahs, Juz and Bookmarks tabs render real content; the reader pages, bookmarks and analyses.

Files: `shared/src/data/api/ApiModels.kt`, `shared/src/data/api/ApiClient.kt`, `shared/src/screens/QuranScreens.kt`, `shared/src/nav/RouteState.kt`.

Steps:
1. Add Juz DTO/function, a juz-aware verse fetch, and bookmark text fields to the client.
2. Chips switch content: 30 Juz cards, real bookmarks with text (empty/login state), tap opens the reader at the target.
3. `ReaderTarget` supports surah, juz and focus ayah; `ReaderState` gains mode, juz and paging fields; load page 1 then "Load more" until total.
4. Per-ayah bookmark toggle calls create/delete and reflects state; "Analyse verse" uses the selected ayah.
5. Run `./kotlin build`; manual check of Juz 1, Al-Baqarah paging, bookmark add/remove and a bookmark reopen.

## Task 6: Home from real data

Goal: remove the fixed continue-learning card, 75% bar and fixed challenge.

Files: `shared/src/screens/HomeLearnScreens.kt`.

Steps:
1. In the existing load effect, call `/path/plan` and `/challenges/daily`.
2. Render next lesson title/module and `completed/total` percent; click opens `Dest.Lesson` with `next_lesson_id` or the path when none. Render the real challenge prompt and open `Dest.DailyChallenge`.
3. Honest empty/error states; no fabricated progress.
4. Run `./kotlin build`; manual check against the demo account.

## Task 7: Tutor send, errors, retry and resume

Goal: the Tutor composer sends, the chat input fits, and past chats resume.

Files: `backend/app/api/v1/tutor.py`, `backend/app/services/tutor_service.py`, `backend/app/schemas/tutor.py`, `backend/tests/test_tutor.py`, `shared/src/data/api/ApiModels.kt`, `shared/src/data/api/ApiClient.kt`, `shared/src/screens/TutorScreens.kt`.

Steps:
1. Write a failing backend test for `GET /api/v1/tutor/sessions/{id}`: own session returns ordered messages; another user gets 404.
2. Implement the own-only session detail and run the test.
3. Client: `TutorInputBar` uses `weight(1f)`; start-screen send navigates with the draft; `TutorChatArg(reference, initialMessage, sessionId)`; initial message auto-sends; past chat loads messages.
4. Fix retry to re-send the last message; show the server detail on 503 (not configured) and a New chat action that resets state.
5. Run the backend test, `./kotlin build`, and a real chat with `GEMINI_API_KEY`.

## Task 8: Starter deck

Goal: a normal user gets real SRS cards without a manual script.

Files: `backend/app/services/deck_service.py`, `backend/app/api/v1/decks.py`, `backend/app/schemas/deck.py`, `backend/tests/test_deck_starter.py`, `scripts/seed_default_deck.py`, `shared/src/screens/ReviewScreens.kt`, `shared/src/data/api/ApiClient.kt`.

Steps:
1. Write a failing test: `POST /api/v1/decks/starter` creates one deck with 30 corpus-backed cards; a second call is idempotent and returns the same deck.
2. Implement `ensure_starter_deck` from the top-30 roots (corpus text only) and the route; update the seed script to reuse it.
3. Client: when the deck list is empty, provision once and reload; show real cards.
4. Run the backend test and `./kotlin build`; manual check of vocabulary → deck → review.

## Task 9: Docs and full verification

Goal: prove the whole pass and align docs.

Files: `AGENTS.md`, `NOTICE`, `README.md`, `backend/README.md` if present.

Steps:
1. Document the sidecar script, Juz backfill command, parser availability, starter deck and Tutor resume.
2. Add Tanzil metadata attribution to `NOTICE`.
3. Run `uv run pytest`, `uv run ruff check`, `uv run mypy app`, `uv run alembic check`; record counts.
4. Run `./kotlin test` and `./kotlin build`; record counts.
5. Real smoke: sidecar up, free-text parse, corpus tree, `/quran/juz` = 30, juz reader, bookmark toggle, real Home cards, tutor reply, vocabulary cards.
6. Report exact results and deferred items; do not push.
