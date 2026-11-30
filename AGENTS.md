# AGENTS.md

Guidance for AI agents (and humans) working in this repository. Read this first in every session.

## Project Overview

**Jawhar (جوهر): AI-Powered Classical Arabic & Quranic Learning Platform.** Final Year Project, COMSATS University Islamabad, Attock Campus.

Learners study Classical Arabic through the Quran. Core domains:

- **Sarf (morphology):** roots, patterns, verb forms I-X, conjugation, root occurrences.
- **Nahw (syntax):** verse and sentence parsing, grammatical roles (i'rab), dependency trees.
- **AI Tutor:** Gemini-powered chat grounded in verified Quranic references.
- **Vocabulary SRS:** spaced-repetition flashcards, streaks, XP.
- **Adaptive learning path:** assessment, lessons with prerequisites, weak-area tracking.

## Guardrails (non-negotiable)

- **Quranic accuracy is paramount.** A single diacritic error can change meaning. Never edit, regenerate or "fix" Quranic text, translations or annotations by hand. Anything touching the corpus must be validated against the source data before landing.
- **Never invent a Quranic reference.** Any `surah:ayah` produced by code or an LLM must be checked against the `verses` table.
- **Never invent library APIs.** For CAMeL Tools, Farasa, Gemini and similar, confirm function names against the installed package or official docs and run a small real call before building on it.
- **No secrets in git.** `.env`, `*.db` are gitignored; keep it that way. API keys live in `.env` only.
- Do not add code comments unless asked.
- Do not commit unless explicitly requested.

## Current State (update this section as work lands)

Done and tested:
- Remaining-phases integration (2026-11-30, branch `feat/demo-readiness`; not merged to `master`): shared `xp_events` ledger (`2f9c1a7e4b6d`), Redis cache, Nahw evaluation harness, SRS deferrals, admin/CMS, in-app notifications, and gamification are landed. Migration history is linear with head `9b3d5f7a1c42`; rate limiting remains explicitly out of scope.
- Redis cache (cache-only): `app/core/cache.py` (`CacheClient`, `get_cache`, `make_request_cache_key`, `cached_json`), disabled by default (`CACHE_ENABLED`, `REDIS_URL`, `CACHE_KEY_PREFIX`, `CACHE_TTL_SECONDS`), best-effort degradation to no-op with a single warning, and used by `/quran/surahs`, `/quran/roots` and `/quran/verses` plus `/health` reporting. No session, SRS-hot-queue or rate-limit keys were added.
- Nahw evaluation: `scripts/evaluate_nahw.py` scores role_key, raw dep labels and dependency heads against EQTB gold, calls the CamelParser/Farasa sidecars directly (never `/nahw/parse`), and fails closed on bad gold. Despite the harness being tested, both real baselines are honestly `NOT MEASURED` — see `docs/evaluation/nahw-baseline.md` and `docs/evaluation/nahw-evaluation-set.md`; no accuracy numbers are claimed.
- SRS deferrals closed: `srs_cards.suspended` + `srs_review_logs.undone`/snapshot columns (migration `c4d8e1f2a3b5`), suspend/unsuspend, exact undo of all six scheduling fields, daily new-card cap (`SRS_DAILY_NEW_CARDS_LIMIT`), review history exposing `new_state`, `scripts/evaluate_srs.py`, and frontend management controls. Audio, FSRS and retention evaluation remain deferred; `docs/decisions/srs-design.md` is updated.
- Admin/CMS: `users.role` constrained to `user|admin`, `require_admin`, read-only `/admin/users`, `/admin/content/lessons`, `/admin/audit`, and the sole mutation `PATCH /admin/content/lessons/{id}/visibility` with audit rows. Registration cannot self-assign a role; `scripts/create_admin.py` refuses remote/prod URLs and requires `--promote` for an existing account. Quranic corpus text/annotations have no admin edit path; admin destinations are gallery-only in the client.
- Notifications: `notification_settings` + `notifications` tables (migration `c3f7a1d9b5e2`), user-scoped `GET/PATCH /notifications/settings`, `GET /notifications`, `POST /notifications/{id}/read`, `DELETE /notifications/{id}`, idempotent badge-earned notifications suppressed when in-app is off, real settings/inbox UI, and demo seeding. Email/push switches are stored but no external delivery is implemented; no device permission is requested. Badge awards through `ProgressService.check_and_award_badges` queue in-app notifications non-committingly; the caller commits.
- Gamification: `daily_challenge_completions` table (migration `9b3d5f7a1c42`) with a unique `(user_id, challenge_date)` constraint. `GET /progress/summary` reports real XP, weekly XP buckets and badges from the `xp_events` ledger; `GET /progress/leaderboard?period=weekly|all&limit=` ranks active users (weekly = current UTC week from `xp_events`, all-time = `users.xp`) and includes the current user even outside the top N. `GET /challenges/daily` and `POST /challenges/daily/complete` serve a deterministic, corpus-derived challenge (word/verse/root options by DB ids, never invented references), idempotent per UTC day. Badge catalog expanded from 5 to 9 with meaningful criteria (`first_lesson`, `perfect_quiz`, `weekly_xp_100`, `challenge_3`). Summary and leaderboard are best-effort cached with `cached_json`; frontend `ProgressScreen`, `LeaderboardScreen` and `DailyChallengeScreen` are wired to the real endpoints. Tests: `backend/tests/test_gamification.py`, `test_leaderboard.py`, `shared/test/GamificationDtoTest.kt`.
- Auth: register, login, refresh, logout, me, profile update.
- Full Quran corpus ingested (2026-10-04): 114 surahs, 6,236 verses, 77,429 words, 77,429 nahw_annotations (0 verse-level word-count diffs vs EQTB).
- Quran read endpoints (surahs, verses, words, search, `/quran/surahs/{n}/verses/{m}`); verses list supports surah_id, juz_number, page_number filters; search normalizes Arabic (diacritic-insensitive) and reports `matched_field`.
- Morphology service: rule-based clitic segmentation, root lookup from the stored corpus, verb Forms I-X detection, root concordance.
- SRS (L6 completed 2026-11-24): create card, due queue, review (SM-2 variant, ratings 1-4), stats, delete. `graduated` is now terminal mastery (review interval > 21 days) and is excluded from due queue/`due_now`; `ck_srs_cards_state` and `ck_srs_review_logs_rating` added by migration `af458d94019b` (verified upgrade→downgrade→re-upgrade). `POST /srs/cards` validates `word_id` (404 when absent from `words`) and derives surah/ayah when omitted; card responses now carry corpus-derived `word_root`, `word_pattern`, `word_pos_tag`, `transliteration`, `example_surah_number`, `example_ayah_number`, `example_ayah_text` and `example_ayah_translation`, and `FlashcardScreen` shows the example ayah. Full implemented/deferred matrix lives in `docs/decisions/srs-design.md`.
- `words` table extended with pattern/tense/voice/gender/number/person/features_json; `nahw_annotations` table populated from EQTB.
- Bookmarks: `bookmarks` table (user_id, verse_id, note, collection, timestamps; unique per user+verse) with POST create-or-update, GET list (?collection=), DELETE /{bookmark_id} — user-scoped.
- Decks: `decks` table + `srs_cards.deck_id`; GET/POST `/decks`, POST `/decks/{id}/words`, POST `/decks/{id}/words/bulk`, DELETE `/decks/{id}`; `scripts/seed_default_deck.py` seeds a per-user default deck from top-100 roots. Card text/gloss taken verbatim from the `words` table (words.translation_en backfilled from EQTB 2026-10-04).
- User progress: review transactions update `users.xp` (rating-scaled, with an `XPEvent` ledger row `srs_review`), `streak_days` and `last_review_date` (UTC; single source of truth via `compute_streak_update`); badges + user_badges added, 9 seeded badges, `GET /api/v1/progress/badges`.
- `/quran/roots`: roots ranked by occurrence count with min_count/pos_tag/surah_number filters and limit ≤ 500.
- CAMeL Tools installed as optional `nlp` extra (`uv sync --extra nlp`); `analyze_word` prefers corpus data, else CAMeL, else rule-based; response carries `source` (corpus|camel|rules); CAMeL calls memoized with an in-process LRU. `scripts/camel_smoke.py` exercises the analyzer.
- Sarf eval (2026-10-20, redesigned): `scripts/evaluate_sarf.py` reports three numbers from one seeded sample — (a) real-root words (the only number compared against the 90% PRD target), (b) rootless words (gold = EQTB placeholder `ـ`; correct only when the prediction is empty/None), (c) combined — and prints mode, seed, sample size, skipped counts with reasons, and how many real-root matches relied on the weak-`#` wildcard. `--analyzer-only` is the default (corpus never consulted); `--via-endpoint` restores the old circular path; `--pos` / `--min-length` (undiacritized text length) subset the pool; error CSV gains `predicted_raw` (analyzer output before normalisation) and `analyzer` columns. Scoring: predictions pass through `camel_service.convert_weak_placeholders` (one documented function; `#` = weak radical CAMeL leaves unspecified — verified against installed camel_tools: قول → `ق.#.ل`, وجد → `#.ج.د`, geminates written in full `ح.ل.ل`), then `morphology_service.score_root_prediction` → `(correct, relied_on_weak_wildcard)` (replaced `roots_equivalent`); an unresolvable `#` acts as a wildcard over weak letters. Analyzer fixes (unchanged): `camel_service` skips fake roots (`O` = BERT OOV fallback, `NTWS` = abbreviation entries), falls back to the plain analyzer, then to the `_spelling_variants` orthographic ladder; `analyze_word`'s corpus lookup matches the raw input spelling and prefers exact-row matches over stem matches (بدْعًا → exact row, not stem دعا → دعو). All measured numbers, protocol history and raw outputs live in `docs/evaluation/sarf-baseline.md`; earlier 500-word-sample figures cited here previously are superseded by the 1000-word split-test runs recorded there.
- Lexicon-ranked analysis pick (2026-10-21): `camel_service.best_analysis(analyses, lemmas, roots, *, rank=True)` chooses among CAMeL's usable analyses — signals in order: lemma in the train-lexicon set, root in the train-lexicon set, the analyzer's own log-prob score (`_analysis_score`, `-99.0` sentinel skipped), original order; `rank=False` keeps the old first-usable behaviour. Sets are built once and cached by `_get_lexicon` from **train = odd-numbered surahs** (`_load_lexicon`, read-only sqlite on `backend/jawhar.db`; missing DB → empty sets, no crash); membership uses `lexicon_key` (dagger alif → alef, `ءا` collapse, hamza-seat swaps, dot strip — membership only, never output). `analyze_with_camel(word, *, rank=True)` threads the flag (cache keyed `(word, rank)`); `analyze_with_bert` passes it to its plain fallback. `scripts/evaluate_sarf.py` gained `--no-lexicon` (old behaviour) and `--split {all,test}` (test = even-numbered surahs only, so no eval word's label is in the lexicon; `--split all` + lexicon on is refused as circular). Paired comparison (1000-word samples, `--split test`, plain analyzer): (a) 434/632 = 0.687 → 448/632 = 0.709 (seed 42) and 483/657 = 0.735 → 485/657 = 0.738 (seed 7); all runs still `BELOW TARGET`. Raw outputs + tables in `docs/evaluation/sarf-baseline.md` ("First-analysis vs lexicon-ranked"). Tests: `backend/tests/test_camel_ranking.py` (fake analyzer, three hand-made analyses).
- Whole-verse BERT + train-split lemma→root remap (2026-10-21): `camel_service.disambiguate_verse_with_bert(verse_text)` splits the verse's stored text on whitespace and disambiguates all tokens in one BERT call, returning `{word position: analysis}` keyed like `words.position`; callers fall back to the single-word path when the token count disagrees with the stored word count (468/6236 verses do). `camel_service.remap_root_by_lemma(analysis)` replaces a real CAMeL root with the corpus root most frequently recorded for its lemma **in train (odd) surahs only** (map built inside `_load_lexicon`; analyses without a real root and unattested lemmas are untouched; returns the same object when nothing applies). `set_lexicon_exclusion((low, high))` removes a surah range from the lexicon and map (held-out evaluation). `scripts/evaluate_sarf.py` gained `--bert` whole-verse batching, `--lemma-remap` (remapped predictions counted and labelled `+lemma-remap` — corpus-assisted pipeline metric, not analyzer output) and `--heldout-surahs LOW-HIGH` (every eligible word of the range, range excluded from lexicon/map; refused with `--via-endpoint`; `--lemma-remap` + `--split all` refused as circular). Measured (reproduce: `uv run python ../scripts/evaluate_sarf.py --bert --split test --sample 1000 --seed 42 --lemma-remap`): best config `--bert --lemma-remap` gives (a) 598/634 = 0.943 (seed 1), 574/632 = 0.908 (seed 42), 598/657 = 0.910 (seed 7) — all PASS — but held-out surahs 100–114 gives 202/232 = 0.871 (BELOW TARGET, `uv run python ../scripts/evaluate_sarf.py --bert --heldout-surahs 100-114 --lemma-remap`); the pre-agreed >3-point held-out guard triggered and the user chose to keep the fix with honest documentation (same-set held-out gain: 0.776 → 0.871). (b) is 0.000 in every BERT run (BERT never abstains). All tables, raw outputs, the final summary and the "Gap to target" error buckets are in `docs/evaluation/sarf-baseline.md`; repo `sarf_eval_errors.csv` = best-config seed-7 run (402 rows). Tests: `backend/tests/test_camel_ranking.py` (incl. remap + held-out exclusion + cache-reset tests), `backend/tests/test_morphology.py` (fake-disambiguator verse tests).
- `POST /morphology/conjugate`: past/present/imperative for sound roots only; weak/hamzated/doubled roots return explicit `unsupported_reason`. Built from the existing VERB_FORMS_CATALOG (`fill_pattern` + `IMPERATIVE_PATTERNS`).
- `GET /morphology/word-family/{root}`: distinct lemmas grouped by pos_tag with counts and one real example verse each; `GET /morphology/patterns`: verb forms catalog + static noun patterns (`app/db/noun_patterns.py`) with example words resolved from the `words` table (null when absent — never invented).
- Nahw (syntax) module (2026-10-21, dual parser option 2026-11-30): `GET /nahw/verse/{surah_number}/{ayah_number}` returns tokens joined from `words` + `nahw_annotations` (position, `text_uthmani`, `role_ar` = EQTB label verbatim, `role_key` = UI legend key, `role_en`, `dep_type` raw, `irab` in Arabic, `head_index`, `head_surah_number`, `head_ayah_number`, `sentence_index`); 404 when the verse is missing, and 200 with `has_annotations: false` plus an explicit `message` when it exists but has no treebank rows (never a guess). `POST /nahw/parse` takes `{text, is_quranic?, parser?}` where `parser` is `"camelparser2.0"` or `"farasa"` (default `NAHW_DEFAULT_PARSER`, currently `camelparser2.0`); unknown parser fails closed with 422. Corpus-first is preserved regardless of parser: exact `text_uthmani`, then exact `text_imlaei`, then diacritic-insensitive comparison (`normalize_arabic`) returns `source: "corpus"`. Because 271 verses share their exact text, a text matching more than one verse returns **409** listing candidates. `is_quranic: true` with no corpus match returns **404** rather than sending claimed Quranic text to a parser. Non-corpus, non-Quranic text is routed to the selected sidecar: CamelParser2.0 MLE+CATiB (`NAHW_PARSER_URL`, `services/nahw_parser/`) or Farasa/ArabicRBGParser wrapper (`NAHW_FARASA_PARSER_URL`, `services/farasa_nahw_parser/`, same `/health` + `/parse` contract; QCRI research-only, jars/models not vendored, real-jar smoke skipped when artifacts absent). Unreachable sidecar → 503, malformed/empty payload → 502 (never silent empty 200). CATiB/Farasa dep-label normalization maps `---/--/_` to ROOT before role mapping; unknown labels map to `other` and are logged once. Machine-parsed output is labeled with parser name in the UI and is never presented as corpus gold. `nahw_backfill.derive_word_annotations` turns raw EQTB rows into word-level annotations: head references are scoped by `(chapter_id, sentence_id)` (a sentence may span verse boundaries — verified: every STEM head resolves under that scope, 0 unresolved), `head_index` is the head word position, with two sentinels because positions are 1-based: `-1` = no separate head word (the EQTB sentence root or a clitic attached to the same word) and `0` = the head is an elided element EQTB records as a `(*)` placeholder (e.g. the `خبر` of `لا` in 2:2). An EQTB sentence can span verses (838 of 11,693 sentences, 1,064 head edges), so since migration `ce4c019d30bb` each head also stores `head_surah_number` + `head_ayah_number` (null whenever `head_index <= 0`); the 2026-10-26 re-backfill set 53,648 head verses, 20,182 `-1` (12,897 sentence roots + 7,285 self-clitics) and 3,599 elided heads, and every `head_index >= 1` resolves inside its own head verse (0 exceptions — 195 rows point beyond their own verse, all cross-verse and resolvable via the head verse). `role_key`/`role_en` come from `ROLE_DEFINITIONS` in `nahw_service.py` by exact label first, then longest Arabic marker, with the `اسم …` family split into inna/kana/kada/other and `خبر …` staying `khabar`: 98.97% of the 77,429 rows now get a specific key (35 keys), leaving only 13 rare rhetorical labels (801 rows) as `other`. `irab` translates EQTB `nominal_case` (NOM/ACC/GEN) and `verb_mood` (MOOD:SUBJ/MOOD:JUS) to مرفوع/منصوب/مجرور/مجزوم (case and mood never mixed). `sentence_index` added by migration `ab2e22cddb71` (+ `(verse_id, sentence_index)` index). Backfilled 2026-10-21 via `scripts/backfill_nahw_syntax.py` (77,429/77,429 updated, 0 mismatches, 0 missing). `parse_eqtb` now emits these fields so a fresh ingest is correct too. `NOTICE` added with full corpus attribution (Tanzil CC BY 3.0, EQTB CC BY 4.0 with contributors + DOI, corpus.quran.com GPL usage note). Tests: `backend/tests/test_nahw_backfill.py` (derivation on real 1:1/1:2/1:3 rows, ref-0 head, elided head, cross-verse, multi-STEM, backfill-script dry run + rerun), `tests/test_nahw_ingest.py` (ingest mapping/idempotence, cross-verse head, `parse_eqtb` head verse), `tests/test_nahw_roles.py` (legend), `tests/test_nahw_endpoints.py`, `tests/test_nahw_parse.py`, `tests/test_nahw_explain.py`, `tests/test_quran.py`.

- Frontend screens: `Screens.kt` holds one `ScreenSpec` per **visual state**, and each spec carries a `real` flag. 88 entries total: 48 numbered + 28 state/edge-case + 7 dark-mode + 4 admin + 1 word-popup. `Screens.real` (51) is the app's routable catalog; `Screens.byId` (all 88) is used only when `AppState.galleryEnabled` is true. Never register a *state variant* (error, empty, skeleton, dialog, dark mode) as a routable destination — the host screen renders it from its own state, and the spec stays `real = false` for design review.
- Lesson flow: one destination (`Dest.Lesson`), same shape as placement. `LessonScreen()` steps through intro → content steps → quiz → complete. Lesson copy lives in `Mock.lessonFormI` (`Lesson` / `LessonStep` / `LessonQ`); `Mock.lessonScore` grades accuracy.
- Placement assessment: one destination (`Dest.Placement`), not three. `PlacementScreen()` holds a `step` index (0 = intro, 1..n = question, n+1 = result) and an answer list; the three visual steps are `PlacementIntroStep`/`PlacementQuestionStep`/`PlacementResultStep`. Questions live in `Mock.placementQuestions` (a `PlacementQ` per item, tagged with a `skill`); `Mock.placementScore(picks)` grades them per skill. The result step's "Review answers" action sets `reviewing = true` and returns to question 1, where each question shows its correct/incorrect state; stepping past the last question returns to the result. Swapping in a real endpoint means replacing the `Mock` lookup, not the screen.
- A `Dest.*` entry must render the flow's `XxxScreen()` state machine, never a `XxxStep()` preview — a step preview has no-op callbacks, so its buttons silently do nothing. Gallery previews live under their own string ids with `real = false`.
- Screen state that must outlive its composable lives in `nav/RouteState.kt`: `ScreenSession` (provided as `LocalSession`, remembered once in `App()` next to `JNav`) holds a `ReaderState` (ayah reader: surah, verses, scroll, selected word, popup) and a `ReviewState` (flashcard queue, index, reveal). Plain `remember` is disposed the moment a screen leaves the composition, so it does not survive navigation. New long-lived screens add a field to `ScreenSession`, not a global on `AppState`.
- Motion: every animation reads from `design/Motion.kt` — never a literal `tween(...)` or `CubicBezierEasing(...)`. `JawharMotion.spatialFast/Default/Slow` move things on screen and may overshoot; `effectsFast/Default/Slow` animate colour and opacity and land dead on target. Values are the M3 Expressive scheme from m3.material.io, generic in `T` so one spring drives `Float`, `Dp` and `Color`. Wrap with `motion(...)` so `JawharMotion.reduced` collapses it to a snap. The only legal exceptions are `infiniteRepeatable` decorative loops in the onboarding, which springs cannot drive.
- Navigation: `JNav.stack` is a list of `Route(dest, arg)`. `nav.go(Dest.Xxx, arg)` pushes, `nav.reset(Dest.Xxx)` clears the stack (post-auth / logout only), `nav.tab(JTab.Xxx)` switches tabs and sets the crossfade flag. A step *within* one flow is state, not a destination (placement is the reference example). Pass per-screen data via `arg` + `nav.currentArg`, never via a global on `AppState`.
- Desktop shell shows a gallery sidebar for browsing all 88 screens.
- Custom design system (`shared/src/design/`): `JawharColors` (light + dark tokens, 7 i'rab role colours), `JawharType` (Arabic + Latin scales), `JI` icon set, `Cards`, `Controls`, `Layout`, `Shapes`, `JLogoMark`, `JStarBadge`, `JArabic` RTL wrapper, `SquircleShape`, `softShadow`, `starOrnaments` canvas helpers.
- KMP API client (`shared/src/data/api/`): `ApiClient` (Ktor-based, expect/actual per platform), `ApiModels.kt` with serializable DTOs for all backend domains; `Session` object for token storage; `AuthApi` + `authorizedGet/Post` helpers; extension fns for SRS due/review/stats, Quran search, roots, conjugate, word-family, patterns, badges.
- Health endpoints: `GET /health` (full — DB ping, uptime, version, platform), `GET /health/ready`, `GET /health/live`.
- L1–L5 learning path (2026-11-23/24, backend complete on branch `feat/learning-path`, merged into `master` 2026-11-24): one lesson per Quranic root, ranked by occurrence count (≥3) with bands beginner 1–40 / intermediate 41–120 / advanced 121–300; seeded 300 lessons, 2,604 `lesson_words`, 299 prerequisite links (top-300 roots cover 83.5% of rooted word tokens). Live routes: `GET /path/plan`, `GET /path/lessons`, `GET /path/lessons/{id}`, `POST /path/lessons/{id}/complete`, `GET /path/assess`, `POST /path/assess`, `POST /path/lessons/{id}/quiz`, `POST /path/quiz/{attempt_id}/submit`, `GET /path/progress`. `user_lessons.status` follows the spec (`not_started|in_progress|completed`); `locked`/`available` are derived from prerequisites and band-only visibility. Quizzes are 5 questions in fixed order root/meaning/fill_blank/pos/root, pass 4/5; every prompt, distractor and hidden token comes from corpus rows by id (fill_blank hides by stored position, never by editing verse text). Assessment is a fixed 20-question bank (5 per type) placed 0–7 beginner / 8–14 intermediate / 15–20 advanced. XP: +20 on first lesson completion, +2 per correct answer on a lesson's first submitted quiz attempt (replays award 0 but still create SRS cards). Active days (SRS review, quiz submit, lesson completion) update `users.last_activity_date` and UTC streak. Wrong answers create cards through `SRSService.create_card` in a per-lesson source deck named `Lesson: <title>`, deduped by `(user_id, deck_id, word_id, item_type)` via partial unique index `uq_srs_cards_user_deck_word_type`. `GET /path/plan` also returns a deterministic `next_items` queue: individual corpus word/root items from unlocked lessons in `user.level`, ordered by lesson sequence/id and lesson-word sort order/word id, excluding word ids already answered correctly in submitted lesson quizzes or already held in SRS cards. `GET /path/progress` reports band counts + percent, module totals, XP/streak/last activity, next lesson and the 10 newest submitted quizzes (`recent_quizzes`, newest-first). L5 adds `words_learned` (distinct correctly answered word ids), `roots_learned` (distinct non-placeholder roots from those words), `quiz_scores_over_time` (all submitted lesson attempts, chronological) and embedded `srs` stats from `SRSService.get_stats()`; the top-level `streak_days` is copied from that SRS result so the day boundary is identical, and a brand-new user gets valid empty values. L5 adds no table or migration. Migrations: `4521c5f0faf9`, `1e87e444a611`, `773c5ce44f99`, `1107abd0700a`, `b7224c79c2f2` (applied to real DB; the L6 head is `af458d94019b`). Root/lemma frequencies are computed live from `words` by `app/services/frequency_service.py::FrequencyService` — the planner uses the existing covering indexes `ix_words_root` and `ix_words_lemma` (1,642 roots ≈13ms, 4,832 lemmas ≈22ms median on the real DB), so no frequency table exists. L2 evidence: real-DB `EXPLAIN QUERY PLAN` uses `SEARCH words USING COVERING INDEX ix_words_root` / `ix_words_lemma`; 1,642 roots and 4,832 lemmas complete in ~13 ms / ~22 ms median; `backend/tests/test_frequency_service.py` uses a small hand-made word set. L3 quiz generation is pure (`app/services/quiz_service.py`): `generate_question`/`generate_quiz` take only corpus-derived rows plus a seed and return internal `GeneratedQuestion` objects carrying `correct_index`, `explanation` and `reference` (`surah`, `ayah`, `word_id`); public `QuizQuestion` responses hide the answer key, and fill-blank responses hide `word_id`. Distractors are other roots/glosses/tokens from `words` rows in this order: same POS + similar length → same POS any length → other POS similar length → other POS any length. Strict same-POS/similar-length only failed for rare `INTG` roots `كيف`/`اني` (`Not enough root distractors for part of speech INTG: need 3, found 1`), so the tiered fallback was kept to keep all 300 lessons quizzable. Insufficient corpus data raises `QuizGenerationError` → HTTP 409. Tests: `backend/tests/test_quiz_generator.py` (same seed → same quiz, correct option once, no duplicate options, distractors differ, clear insufficient-distractor error) plus quiz-service, endpoint and SRS invariant tests. Real-DB invariant run (2026-11-23): 300/300 lesson quizzes and the 20-question assessment generated, 1,520 questions checked, 0 answer-key/duplicate/leak issues, 600 root questions of which 4 used fallback; lesson quiz build median 291.7 ms / max 437.5 ms. L4 quiz endpoints (2026-11-24): generation stores questions plus the answer key server-side and returns an answer-free `QuizStartResponse`; submission grades in the service, persists `QuizAnswer` rows with each question's explanation, returns score/results/`srs_card_ids`, rejects a second submit with 409 and another user's attempt with 404, and returns 422 for an out-of-range choice. Public quiz DTOs expose no `correct_option_id`, `answer_key`, `correct_index` or `explanation`; `SRSCardCreate`/`SRSCardResponse` now carry `deck_id`. Tests: `backend/tests/test_path_quiz.py` (generate/submit/explanation/401), `backend/tests/test_quiz_srs.py` (source deck, dedup), `backend/tests/test_srs.py` (deck id). L5 tests: `backend/tests/test_path_l5.py` (new user, one quiz, several SRS reviews, two explicit UTC days). Final checks (2026-11-24): `uv run pytest` → 375 passed in 89.37s (0:01:29); `uv run ruff check` → All checks passed!; `uv run mypy app` → Success: no issues found in 70 source files; `uv run alembic check` → No new upgrade operations detected. POS code→label map in `app/db/pos_labels.py` comes from the official QAC tagset but still needs native-speaker/linguist sign-off.
- Demo seed (2026-11-24, updated 2026-11-30 for gamification/notifications): `scripts/seed_demo.py` creates or refreshes the dedicated `demo@jawhar.app` account (password `JawharDemo123!`) and prints the login. It refuses URLs containing `prod` or a non-local non-SQLite host, and reruns replace only that account's data. On the real corpus it produces 2 decks × 30 cards from `words` rows (fronts/backs/roots/references verbatim), 4 completed beginner lessons plus lesson 5 in progress, 5 submitted quizzes scoring 5/5, 4/5, 3/5, 4/5 and 2/5 (wrong answers create lesson-deck cards), 100 SRS reviews spread over the last 14 UTC days, a 14-day streak, 50 graduated cards, 12 due cards, 3 deterministic daily-challenge completions with matching XP events, notification settings/badge notifications, and all 9 badges; XP is recomputed from the same constants (lesson 20, quiz 2/correct, review rating table). Tests: `backend/tests/test_seed_demo.py` (10: production guard, corpus guard, screen-ready data, real-word cards, mixed quiz results, 14-day history, due queue, badges, idempotent reruns, login formatting). The root README has the command.

Not done:
- ~~Full Quran data~~ — done 2026-10-04 (77,429 words ingested).
- ~~`Word` model lacks pattern...~~ — added 2026-10-04, with migration.
- ~~No `nahw_annotations` table~~ — added and populated 2026-10-04.
- ~~Frontend still runs on hard-coded sample data; no API client yet~~ — mock UI complete 2026-10-10; `ApiClient` scaffolded and wired to all existing backend endpoints.
- I'rab explainer (2026-10-25): `GET /nahw/explain/{word_id}` (login required) loads the `words` row, its `nahw_annotations` relation and the surrounding `verses.text_uthmani` + translation from the database, builds a prompt that contains only that data, and calls Gemini through the single LLM wrapper `app/services/llm_client.py` (env `GEMINI_API_KEY`, `GEMINI_MODEL`, timeout + retry settings in `config.py`; the Google SDK is the optional `llm` extra). The prompt forbids inventing grammar or Quranic references, forbids generating Quranic text, and requires an explicit "data unavailable" answer for null fields; the response returns the explanation plus `grounding` (morphology, relation, verse text, `missing_data`). Explanations are cached in-process by `(word_id, language)`; `language` comes from `user.ui_lang` (`ur` → Urdu, otherwise English). Gemini is never asked to output Quranic text and no reference is fabricated. Tests use the scripted fake in `backend/tests/fake_llm.py`: `tests/test_nahw_explain.py`, `tests/test_llm_client.py`.
- Tutor conversation storage (2026-11-15): `chat_sessions` (id, user_id → users CASCADE, title default "New session", timestamps; index `(user_id, updated_at)`) and `chat_messages` (id, session_id → chat_sessions CASCADE, role restricted by a CHECK to `user|assistant|system`, content, `citations_json` JSON, `retrieved_verse_ids` JSON, model, prompt/completion token counts, `incomplete` boolean (default false, non-null), timestamps; index `(session_id, created_at)`). Migrations: `7ee6227f7804` creates the tables off `ce4c019d30bb`; `1df9dc99ec6d` adds `incomplete` (head); upgrade→downgrade→re-upgrade and `alembic check` verified on a scratch SQLite file. Models: `app/models/chat.py`, tests: `backend/tests/test_chat_models.py`.
- Tutor context builder (2026-11-16): `app/services/tutor_context.py` assembles the Quran block the Tutor sends to Gemini, using only the database (no model call). `TutorContextService(db).build(message=..., languages=..., reference=ContextReference(...), max_chars=...)` resolves an explicit reference (surah/ayah or `word_id`) first, then a `surah:ayah` pair or a surah name found in the message (English transliteration, English or Arabic; name-only → ayah 1, `MAX_REFERENCES = 3`). A reference that does not resolve is listed in `unresolved_references` and stated in the text as "not found in the corpus" — never guessed; a message with no reference says so. Each verse block carries Uthmani + Imlaei text, translations for the requested languages (`en`/`ur` columns only; unsupported codes and null columns render "not available in corpus"), the verse words (position, uthmani text, root, lemma, POS, gloss) and the `nahw_annotations` rows (role/dep/head/i'rab/sentence, `word=<position>`), or "Nahw: not available in corpus" when absent. Output is capped by `TUTOR_CONTEXT_MAX_CHARS` (default 6000) in priority order — referenced verse first, unresolved note last — with an honest `truncated` flag; citations return as `TutorCitation(surah, ayah)` / `.as_dict()`. `scripts/print_tutor_context.py "<message>"` prints the exact block (options: `--surah/--ayah`, `--word-id`, `--lang` repeatable, `--max-chars`, `--json`). Tests: `backend/tests/test_tutor_context.py` (14, all on `seed_quran_data`).
- Tutor endpoints (2026-11-17): `POST /api/v1/tutor/chat` (auth) takes `{message (1..2000 chars), session_id?, reference?: {surah_number, ayah_number, word_id}}` and returns `{session_id, reply, citations: [{surah, ayah}], model, usage: {prompt_tokens, completion_tokens}, truncated_context, unresolved_references}`. The service checks the per-user daily limit **first** (`TUTOR_DAILY_MESSAGE_LIMIT`, default 40; counted from today's `role='user'` `chat_messages` rows joined to the user's sessions — no counter table, no new migration) and raises 429 with a clear message. A missing session creates one (title "New session"); a supplied session is loaded with `user_id` filtering and 404s when not owned. It builds the context with `TutorContextService`, then sends `select_history(...)` — newest messages that fit `TUTOR_HISTORY_MAX_TOKENS` (default 2000, chars/4 estimate; the newest message is always kept) — to the single `LLMClient` wrapper (`LLMNotConfiguredError`/`LLMError` → 503). The system prompt lives in one reviewable constant, `TUTOR_SYSTEM_PROMPT` in `app/services/tutor_prompts.py` (TRD §7.3 rules + never generate Quranic text/translations/roots/references, cite only context `surah:ayah`, say data unavailable, level/language aware), formatted by `build_tutor_system_prompt`. Quranic text in prompts is the DB context block; the learner's raw question is what is stored. Both messages are stored only after a successful generation: user message with `retrieved_verse_ids`, assistant message with `citations_json`, `retrieved_verse_ids`, model and token counts; `session.updated_at` is touched. Returned citations are parsed from the reply (marks `surah:ayah`), intersected with the context citations **and** re-checked against `verses`/`surahs`, so a reference the model makes up (even one that exists elsewhere in the corpus) never reaches `citations`. `GET /api/v1/tutor/sessions` (own sessions, message_count, newest first) and `DELETE /api/v1/tutor/sessions/{id}` (own only, 204; cascade removes messages) are also live. Tests: `backend/tests/test_tutor.py` (14, `FakeLLMClient` only, no network): success + storage, multi-turn history, 401, another user's session 404, 429, 503 (failure and not configured), 422 too-long, unknown-reference filtering, request reference, session list/delete, history-budget helpers.
- Tutor streaming (2026-11-17): `POST /api/v1/tutor/chat/stream` (auth, same body as `/tutor/chat`) returns server-sent events. Reuses `TutorService.prepare()` (quota, session ownership, context, history) so preflight errors 401/404/422/429 come back as normal HTTP before the stream opens; only a successful preflight starts `text/event-stream`. Events are written by `format_sse_event` in `app/api/v1/tutor.py`: `token` (`{"text": "…"}` per chunk), `done` (the full `TutorChatResponse` with `incomplete: false`) and `error` (`{"detail": "…", "incomplete": true}`). Responses set `Cache-Control: no-cache`, `Connection: keep-alive`, `X-Accel-Buffering: no`. `LLMClient.stream` (`app/services/llm_client.py`) yields `LLMStreamEvent`; the base implementation falls back to a single `generate()` event, `GeminiLLMClient` overrides it with `generate_content_stream` (awaited coroutine returning an async iterator). The assistant row is stored on both finish and failure: partial text is kept, `chat_messages.incomplete` is set, citations are empty, token counts null; a failed generation still stores the learner's question so it counts toward the daily limit. `tests/fake_llm.py` gained `stream_chunks`, `stream_error`, `stream_error_after` and `stream_calls`. Tests: `backend/tests/test_tutor_stream.py` (8, `httpx` streaming against the fake): token/done delivery + stored complete row, partial + `error` + stored incomplete row, failure before first token, citations not in context dropped, 429 before streaming, another user's session 404, 401, 422 too long.
- Tutor evaluation set (2026-11-17): `docs/evaluation/tutor-questions.md` holds 30 fixed questions — 10 roots/meanings (group A), 10 grammar of a named verse (group B), 10 refusal/redirect (group C) — with the doc as the source of truth for `scripts/evaluate_tutor.py`. Every A/B question carries database anchors (`Verse`, `Word position`, `Word`, `Expected root`/`Corpus gloss` or `Corpus role`/`Corpus i'rab`); group C carries a `Refusal` kind (`ruling`, `memory`, `missing-verse`). `--dry-run` re-validates every anchor against `backend/jawhar.db` (word text, root, gloss, role, i'rab, and that 200:1 is absent) and writes `docs/evaluation/tutor-questions-validation.txt`; the anchors passed 30/30 on 2026-11-17. A real run uses `TutorService` with the real Gemini client, creates a fresh evaluation user per run (30 questions fit the default 40/day limit) and refuses to run when `GEMINI_API_KEY` is unset. Mechanical per-question checks: `answered`, `citations_in_db` (every returned surah:ayah exists), `refusal` (group C phrase list) and `verse_text_faithful` (Arabic spans of 10+ letters must match `verses.text_uthmani`/`text_imlaei`; spans made only of grammar terms from the corpus are ignored). Results are written as a Markdown transcript + JSON under `docs/evaluation/tutor-runs/`; the saved report states that pass/fail is not an accuracy score and must be reviewed by eye. No real Gemini run has been made yet (no API key in the environment), so no pass rate is claimed. Tests: `backend/tests/test_evaluate_tutor.py` (5: question-set shape, Arabic-span/corpus check, refusal phrases, unknown citation, service error).
- Still missing: real Nahw baseline numbers and Farasa-vs-CamelParser quality comparison (harness and sidecar wrappers exist; real QCRI jars/models are not vendored/installed, so real-jar smoke is skipped), and rate limiting (explicitly out of scope). SRS-specific deferrals (audio, FSRS, retention evaluation, offline cache, Redis hot queue) remain; suspend/undo, daily caps, core deck management and deck-scoped review are now wired. Email/push notification delivery is stored but not implemented. External cron keep-alive and deployment env wiring remain manual.
- Frontend API wiring complete (2026-10-10): `HomeScreen`, `SurahListScreen`, `SearchScreen`, `SarfEngineScreen`, `WordFamilyScreen`, `ConjugationScreen`, `FlashcardScreen`, `VocabularyScreen`, `ProfileScreen`, `BadgesScreen`, `LogInScreen`, `SignUpScreen` all wired to real API via `LocalApi`. `AppState` singleton + `LocalApi` CompositionLocal added in `data/AppState.kt`.
- Progressive navigation enabled: Gallery panel hidden behind configurable flag `AppState.galleryEnabled` (default `false`), allowing the app to run in its true progressive user flow (Splash -> Onboarding/Placement/Login -> Main Bottom Tabs: Home, Learn, Quran, Tutor, Profile -> Surah Reader with real API verses).
- Android system back button / gesture handled via expect/actual `SystemBackHandler` in `App.kt`, tracking stack history and falling back to the Home tab before exiting.
- Onboarding guide screens updated: fixed 360dp card height preventing reshuffling, morphing animated background/star gradients, custom vector scenes for Quran reader, Sarf morphology tree, and AI Tutor/SRS dialog. Dynamic button row adapts from "Next" to split "Back"/"Next" to full-width "Get started" with smooth text animation in `JButton`.
- Desktop runtime: default window size configured to a mobile viewport (`412.dp x 860.dp`, centered) in `desktopApp/src/main.kt`.
- Screens still on mock data: `HomeLearnScreens` (learning-path endpoints now exist but the screen is not wired to them yet).
- Placement and lesson content in the UI are still mock-backed: `Mock.placementQuestions` (12 questions) and `Mock.lessonFormI` (5 content steps, 5 questions). Backend `GET/POST /path/assess` and `/path/lessons` now exist but the client has not switched over. **The Arabic in the mock questions needs sign-off from someone who knows the language before shipping** — the questions set a learner's starting level.
- Frontend stability fixes landed (2026-11-20):
  - **Theme persistence**: `AppState.themeMode` (`ThemeMode.System`/`Light`/`Dark`, default System) added to `shared/src/data/AppState.kt`; `App()` computes `dark` from it + `isSystemInDarkTheme()` and passes it to `JawharTheme(dark=...)`; `AppearanceScreen` theme selector now writes to `AppState.themeMode`, so the choice survives navigation and no longer resets the app on change.
  - **Error states**: `HomeScreen`, `ProfileScreen` and `BadgesScreen` now show an inline error state ("Could not load … Check your connection") with a "Try again" button when the backend is unreachable, instead of silently swallowing API exceptions. Sarf/Conjugation/WordFamily already had loading/failure handling.
- **Full frontend-to-backend API integration** landed (2026-11-20): every backend endpoint now has a corresponding Ktor client function in `shared/src/data/api/ApiClient.kt` and DTOs in `shared/src/data/api/ApiModels.kt`.
  - **Auth**: refresh, logout, update profile
  - **Quran**: getSurah, getVerseById
  - **Morphology**: segment, listVerbForms, rootConcordance (analyze/conjugate/wordFamily/patterns already existed)
  - **SRS**: createCard, deleteCard (due/review/stats already existed)
  - **Bookmarks**: create, list, delete
  - **Decks**: create, addWord, addWordsBulk, delete
  - **Nahw**: nahwVerse, nahwParse, nahwExplain
  - **Tutor**: tutorChat, tutorSessions, tutorDeleteSession
  - **Health**: health, healthReady, healthLive
- **Screens wired to real backend** (no longer mock-backed):
  - `NahwInputScreen` — calls `POST /nahw/parse`, passes `NahwParseResponseDto` via nav arg to `NahwResultScreen`
  - `NahwResultScreen` — renders real tokens from the API (position, role, i'rab, head index, sentence index), word-tap bottom sheet shows full grammatical breakdown, error state when parsing fails
  - `DailyChallengeScreen` — calls `GET /nahw/verse/1/2`, passes real verse tokens to `NahwResultScreen`
  - `TutorChatScreen` — calls `POST /tutor/chat` to send/receive messages, persists session across messages, supports `reference` nav arg (word/verse lookup), streaming-ready UI, error state
  - `TutorHistoryScreen` — calls `GET /tutor/sessions`, lists sessions with delete (`DELETE /tutor/sessions/{id}`), error/empty states
  - `HomeScreen`, `ProfileScreen`, `BadgesScreen` — error states on API failure
- Animations already present (not changed): `ScreenHost` uses `AnimatedContent` with slide/fade for stack push/pop and crossfade for tab switches; `JFloatingNav` animates tint/scale. True predictive back (gesture-progress tracking) is not available in common KMP Compose — `SystemBackHandler` on Android is a plain `BackHandler(enabled, onBack)` callback, so it cannot be implemented cross-platform without platform-specific `OnBackPressedDispatcher` work.

## Repository Structure

```
my_fyp/
├── AGENTS.md
├── README.md                        # Kotlin Multiplatform project readme
├── backend/                         # FastAPI service (Python)
│   ├── app/
│   │   ├── main.py                  # app factory, CORS, middleware, router mounting
│   │   ├── api/v1/                  # routers: auth, quran, morphology, srs, bookmarks,
│   │   │                            #          decks, progress, tutor, nahw, health
│   │   ├── core/                    # config, security, deps, middleware, logging
│   │   ├── models/                  # SQLAlchemy models (user, quran, srs, deck, badge, bookmark)
│   │   ├── schemas/                 # Pydantic request/response models
│   │   ├── services/                # business logic (auth, quran, morphology, srs,
│   │   │                            #                 deck, bookmark, progress, camel)
│   │   └── db/                      # session, base, noun_patterns
│   ├── alembic/                     # migrations
│   └── tests/                       # pytest suite (conftest with in-memory SQLite)
├── scripts/                         # ingest_quran.py, seed_default_deck.py, camel_smoke.py,
│                                    # print_tutor_context.py
├── services/                        # sarf/ and nahw/ sidecar stubs (future)
├── shared/                          # Kotlin Compose Multiplatform shared module
│   └── src/
│       ├── App.kt                   # root composable; phone/desktop shell split
│       ├── data/
│       │   ├── QuranModels.kt       # domain data classes (Surah, Verse, Word)
│       │   ├── QuranSampleData.kt   # static sample data for previews
│       │   └── api/
│       │       ├── ApiClient.kt     # Ktor HttpClient + all API call fns
│       │       └── ApiModels.kt     # @Serializable DTOs for every backend endpoint
│       ├── design/                  # design-system primitives
│       │   ├── Tokens.kt            # JawharColors light/dark + ShadowTint
│       │   ├── Type.kt              # JawharType (Arabic + Latin scales)
│       │   ├── Theme.kt             # JawharTheme composable, Jawhar ambient
│       │   ├── Core.kt              # JText, JArabic, JIcon, JLogoMark, JStarBadge,
│       │   │                        # tappable, softShadow, starOrnaments, SquircleShape
│       │   ├── Cards.kt             # card composables
│       │   ├── Controls.kt          # buttons, inputs, selectors
│       │   ├── Icons.kt             # JI icon path catalogue
│       │   ├── Motion.kt            # M3 Expressive spring tokens (spatial + effects), motion()
│       │   ├── Layout.kt            # scaffold, tab bar, section labels
│       │   └── Shapes.kt            # SquircleShape + helpers
│       ├── nav/
│       │   ├── Nav.kt               # JNav Route(dest, arg) stack, Dest constants, LocalNav
│       │   └── RouteState.kt        # ScreenSession/LocalSession, ReaderState, ReviewState
│       ├── screens/
│       │   ├── Screens.kt           # ScreenSpec registry (86 entries; Screens.real = 56 routable)
│       │   ├── Gallery.kt           # desktop sidebar gallery panel
│       │   ├── Mock.kt              # static mock data objects
│       │   ├── OnboardingScreens.kt # Splash → Placement (1 dest, 3 steps) → DailyGoal → NotifPermission
│       │   ├── AuthScreens.kt       # SignUp, LogIn, Forgot, Verify, state variants
│       │   ├── HomeLearnScreens.kt  # Home, LearnPath, Lesson (1 dest, 4 steps),
│       │   │                        # DailyChallenge
│       │   ├── QuranScreens.kt      # SurahList, AyahReader, Search
│       │   ├── SarfNahwScreens.kt   # SarfEngine, WordFamily, Conjugation, NahwInput/Result
│       │   ├── TutorScreens.kt      # TutorStart, TutorChat, TutorHistory
│       │   ├── ReviewScreens.kt     # FlashcardFront/Back, ReviewComplete, Vocabulary
│       │   ├── ProfileScreens.kt    # Progress, Leaderboard, Badges, Profile, Settings,
│       │   │                        # EditProfile, Appearance, NotifSettings, Help
│       │   ├── StateScreens.kt      # S01-S27 error/empty/skeleton/dialog/snackbar states
│       │   ├── Common.kt            # shared composables used across screen files
│       │   └── AdminScreens.kt      # AdminLogin, Overview, Users, ContentEditor (wide)
│       ├── theme/                   # legacy Theme.kt (Material3 wrapper — may be removed)
│       └── ui/                      # feature-level view composables
│           ├── QuranReaderView.kt   # ayah reader with word tap + popup
│           ├── SurahListView.kt     # filterable surah list
│           ├── MorphologyLabView.kt # Sarf engine UI
│           ├── SpacedRepetitionView.kt # flashcard review UI
│           ├── AppleComponents.kt   # Apple HIG–style component set
│           └── Components.kt        # shared utility components
├── androidApp/ iosApp/ desktopApp/ webApp/  # platform entry points
├── docs/
│   ├── specs/                       # PRD, TRD, BackendSchema, ImplementationPlan, AppFlow,
│   │                                # UI-UX-Design
│   ├── decisions/                   # srs-design.md, …
│   ├── proposal/ defense/ diagrams/ planning/
└── research/                        # papers, literature review, resource links
```

## Commands

Backend (run from `backend/`):
- Install: `uv sync` (add `--extra postgres`, `--extra redis`, `--extra nlp` or `--extra llm` as needed)
- Migrate: `uv run alembic upgrade head`
- New migration: `uv run alembic revision --autogenerate -m "message"`
- Dev server: `uv run fastapi dev app/main.py` (docs at `http://localhost:8000/docs`)
- Test: `uv run pytest`
- Lint: `uv run ruff check`
- Typecheck: `uv run mypy app`
- Ingest corpus: `uv run python ../scripts/ingest_quran.py`
- Print a Tutor context block: `uv run python ../scripts/print_tutor_context.py "Explain 1:2"`
- Validate the Tutor evaluation set: `uv run python ../scripts/evaluate_tutor.py --dry-run`
- Run the Tutor evaluation (needs `GEMINI_API_KEY`): `uv run python ../scripts/evaluate_tutor.py`

Client (run from repo root, Windows uses `kotlin.bat`):
- Build: `./kotlin build`
- Test: `./kotlin test`
- Run desktop: `./kotlin run -m desktopApp` (opens gallery sidebar for browsing all 88 screens)
- Hot reload: compose hot-reload is enabled via the `hotReload.runtimeApi` dependency in `shared/module.yaml`

A change is done only when `pytest`, `ruff check` and `mypy app` all pass.

## Backend Conventions

Layering: **router (`api/v1`) -> service (`services`) -> models (`models`)**. Routers stay thin; logic lives in a service class constructed with the DB session.

- Every module starts with `from __future__ import annotations`.
- Routers: `APIRouter(prefix="/name", tags=["Readable Name"])`, a module logger `get_logger("api.name")`, explicit `response_model`, `status_code` and `summary` on each route. Inject `DbSession` and `CurrentUser` from `app.core.deps`.
- Services: class `NameService` with `__init__(self, db: AsyncSession)`. Raise `HTTPException` for not-found and permission errors. Always filter user data by `user_id`.
- Schemas: Pydantic v2 with `Field` constraints. Response models that map ORM rows set `model_config = {"from_attributes": True}`. Re-export new schemas in `schemas/__init__.py`.
- Models: SQLAlchemy 2.0 `Mapped`/`mapped_column`, inherit `TimestampMixin, Base`, export in `models/__init__.py` (Alembic imports `app.models`). Index foreign keys and common filters.
- Register new routers in `api/v1/api.py`.
- Schema changes always go through an Alembic migration; never hand-edit the database.
- Tests live in `backend/tests/test_<name>.py`, use the async `client`, `auth_headers`, `db_session` and `seed_quran_data` fixtures from `conftest.py` (in-memory SQLite), and call routes under `/api/v1`.

## Frontend Conventions (KMP shared module)

Package root: `com.meher.jawhar`. All files target the `shared` module (`shared/src/`).

- **Design system**: always import from `com.meher.jawhar.design.*`. Use `Jawhar.colors` and `Jawhar.type` for tokens — never hardcode colours or text sizes.
- **Arabic text**: use `JArabic(...)` (wraps in `LocalLayoutDirection = RTL`). Never pass Arabic strings to plain `Text()` unless direction is already flipped.
- **Navigation**: use `LocalNav.current` to get the `JNav` instance. Navigate with `nav.go(Dest.Xxx)`, back with `nav.back()`, tab switch with `nav.tab(JTab.Xxx)`. Never store `nav` in a field; always read from `LocalNav`.
- **Screens**: register every new screen in `Screens.all` inside `screens/Screens.kt`. Use the `Dest` constant for the id. Group under one of the existing group strings. Default `real = true` only for genuinely reachable screens; state variants and dark-mode entries set `real = false` and are gallery-only.
- **Mock data**: static sample data lives in `screens/Mock.kt` (data classes + `object Mock`). Keep it there; do not scatter inline literals across screen files.
- **API calls**: all Ktor calls go through `ApiClient` in `data/api/ApiClient.kt`. Add new endpoint fns as extension functions on `ApiClient`. DTOs go in `ApiModels.kt` annotated with `@Serializable`.
- **Platform expects**: `createHttpClient()` and `defaultApiBaseUrl()` are `expect fun` in `ApiClient.kt`; `actual` impls live in `src@android/`, `src@jvm/`, `src@ios*/`, `src@wasmJs/`.

## Workflow for Agents

1. Read the relevant spec section before coding (see Specs below). Plan first for anything touching more than one file.
2. One module or endpoint per session. Keep diffs small; no unrelated refactors.
3. Write or update tests in the same change. Unit-test pure logic (schedulers, mappers) directly; test routes through the client.
4. Run the three checks before declaring done and report their results.
5. Use the `add-endpoint` skill for new routes.
6. After finishing, update **Current State** above and any changed commands.

## Specs

- `docs/specs/PRD.md`: features, requirements, acceptance criteria, scope.
- `docs/specs/TRD.md`: architecture, API list, SM-2 rules, NLP contracts, security, caching.
- `docs/specs/BackendSchema.md`: target database schema, SRS contract, Redis keys.
- `docs/specs/ImplementationPlan.md`: milestones and build order.
- `docs/specs/AppFlow.md`, `UI-UX-Design.md`: user flows and screens.
- `research/literature-review-summary.txt`, `research/important_links_to_explore.md`: tools and datasets.
- `docs/proposal/Arabic_Platform_Modules.pdf`: the 32-module list (broader than the PRD scope).

## Known Drift and Open Decisions

The specs and code disagree in places; decide, then align both:

- **SRS design:** Resolved 2026-10-04 (Option A, see `docs/decisions/srs-design.md`): specs were aligned to the code — single `srs_cards` table + `srs_review_logs`, ratings 1–4, `graduated` state. L6 (2026-11-24) closed the remaining gaps listed in the decision memo's coverage tables; FSRS, suspend/undo, daily caps, deck-scoped queues and retention evaluation are documented deferrals.
- **Route names:** Resolved 2026-10-04: TRD updated to match the code — `/srs/due`, `/morphology/*`, `/quran/verses/{verse_id}`.
- **Scope:** the 32-module PDF includes a leaderboard and TTS audio, which the PRD marks out of scope; it lists 15 verb forms while the code has 10.
- **Ownership:** confirm with the project partner which backend parts are finished and who owns the next modules.

## Deployment (Render + Supabase)

**Backend:** Render free web service (native Python, not Docker — Render free tier doesn't support Docker) + Supabase free PostgreSQL.
- `render.yaml` at repo root — declares the `jawhar-backend` service, `rootDir: backend`, health check at `/health/live`, auto-deploy on push.
- **Render dashboard settings:**
  - **Build command:** `pip install uv && uv sync --frozen --no-cache && uv run alembic upgrade head`
  - **Start command:** `uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Env vars to set in Render dashboard** (`.env` is gitignored; `.env.example` is the template):
  - `DATABASE_URL` — Supabase PostgreSQL connection string (`postgresql+asyncpg://...`)
  - `JWT_SECRET` — strong random string (Render can generate)
  - `GEMINI_API_KEY` — only if using the AI tutor; leave empty to disable
  - `CORS_ORIGINS` — include your frontend/domain(s)
  - `DEBUG` — `false` in production
- Supabase: create a free project, copy the PostgreSQL connection string (with `?sslmode=require` if needed) into `DATABASE_URL`.

**Keep-alive (Render free tier spins down after 15 min inactivity):**
- External cron job (e.g. cron-job.org or UptimeRobot) pings `/health/live` every 5 minutes.
- Set `RENDER_BACKEND_URL` secret in GitHub repo settings if using GitHub Actions instead.

**Frontend:**
- Android: build APK locally (`./kotlin build`), distribute manually — no hosting needed.
- Web (optional): `webApp` is a Compose Multiplatform wasm-js target; deploy to GitHub Pages / Netlify (free).
- Desktop: local JVM app, users run it themselves — not hosted. Update `shared/src@jvm/data/api/ApiClient.jvm.kt` `defaultApiBaseUrl()` to your Render URL when live.

**Before first deploy:** smoke-test locally — `uv sync && uv run alembic upgrade head && uv run fastapi dev app/main.py`, then `curl http://localhost:8000/health/live`.

