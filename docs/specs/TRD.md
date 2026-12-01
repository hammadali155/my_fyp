# Technical Requirements Document (TRD)

## AI-Powered Classical Arabic & Quranic Learning Platform

**Version:** 1.0  
**Date:** 2026-03-25  
**Author:** Meher Ali (FA23-BCS-059)  
**Status:** Draft

---

## 1. System Overview

A three-tier architecture: a single Kotlin Multiplatform (Compose Multiplatform) client shared across Android, iOS, Desktop, and Web, a centralized FastAPI REST backend, and specialized AI/NLP services. All data flows through a single REST API so every platform shares identical business logic in one Kotlin codebase.

```
┌──────────────────────────────┐
│  Kotlin Multiplatform Client │
│  Compose Multiplatform UI    │
│  Android · iOS · Desktop ·   │
│  Web (Wasm)                  │
└─────────────┬────────────────┘
              │
              ▼
        ┌─────────────────────┐
        │   FastAPI REST API   │
        │   (Single backend)   │
        └──────┬────────┬─────┘
               │        │
        ┌──────┴───┐  ┌┴──────────┐
        │PostgreSQL│  │   Redis   │
        │ (relational) │ (cache) │
        └──────┬───┘  └──────────┘
               │
        ┌──────┴─────────────────────────┐
        │      AI / NLP Services         │
        │  CAMeL Tools │ Farasa │ Gemini │
        └──────┬─────────────────────────┘
               │
        ┌──────┴─────────┐
        │   Quran Data    │
        │ Quran.com API + │
        │ corpus.quran.com│
        └─────────────────┘
```

---

## 2. Technology Stack

### 2.1 Frontend

| Layer | Technology | Version | Notes |
|-------|-----------|---------|-------|
| Shared UI (all platforms) | Kotlin Multiplatform + Compose Multiplatform | Kotlin 2.x / Compose 1.7+ | One shared UI module targets Android, iOS, Desktop (JVM), Web (Wasm) |
| Targets | Android, iOS, Desktop, Web (Wasm) | — | Target set matches the `kmptest/` spike structure |
| Navigation | Compose Navigation (JetBrains multiplatform) | latest | Multiplatform navigation |
| State / ViewModel | androidx.lifecycle viewmodel-compose | latest | Multiplatform ViewModel |
| HTTP Client | Ktor Client | 3.x | Shared engine per platform; interceptors for JWT |
| Serialization | kotlinx.serialization | latest | Generated DTOs shared with API |
| DI | Koin (multiplatform) | latest | Lightweight |
| Arabic Typography | Amiri / Noto Naskh Arabic bundled via Compose resources | — | Uthmanic-compatible fonts |

### 2.2 Backend

| Layer | Technology | Version | Notes |
|-------|-----------|---------|-------|
| Framework | FastAPI | 0.100+ | Async, auto-OpenAPI docs |
| Language | Python | 3.11 | |
| ORM | SQLAlchemy 2.0 | 2.x | Async SQLAlchemy |
| Migrations | Alembic | 1.x | Versioned schema |
| Validation | Pydantic | 2.x | Request/response models |
| Auth | PyJWT + python-bcrypt | latest | JWT access + refresh |
| Redis Client | redis-py | 5.x | Sessions, rate limiting, cache |
| MQ | (optional) Celery + Redis | — | For batch NLP jobs |

### 2.3 AI / NLP

| Tool | Purpose | Integration |
|------|---------|-------------|
| CAMeL Tools | Morphological analysis, root extraction, diacritization, POS | Python package `camel-tools` |
| Farasa | POS tagging, dependency parsing | Java jar / REST wrapper |
| MADAMIRA | Diacritization (backup/enhancement) | Java tool |
| Gemini 2.0 Flash | AI Tutor chatbot | Gemini REST API |
| corpus.quran.com dataset | Gold-standard morphological annotations | Static ingestion script |

### 2.4 Data

| Store | Purpose |
|-------|---------|
| PostgreSQL 15+ | Users, progress, SRS data, Quran corpus, lesson content, chat history |
| Redis 7+ | Session cache, SRS hot queue, rate-limit counters, NLP result cache |

### 2.5 Infrastructure

| Component | Technology |
|-----------|-----------|
| Web hosting | Vercel |
| API hosting | Google Cloud Run |
| Database | Managed PostgreSQL (e.g., Neon / Supabase / AWS RDS) |
| Cache | Managed Redis (e.g., Upstash / Redis Cloud) |
| CI/CD | GitHub Actions |
| Monitoring | Sentry + uptime monitoring |

---

## 3. Architecture Decisions

### 3.1 Single Backend for All Clients
**Decision:** One FastAPI service exposes versioned REST endpoints.
**Rationale:** Shared business logic; AI/NLP is Python-native; no BFF needed for scope.
**Alternative:** Node.js backend — rejected because CAMeL Tools is Python-only.

### 3.2 Compose Multiplatform Shared UI (KMP)
**Decision:** One shared Compose Multiplatform module serves Android, iOS, Desktop (JVM), and Web (Wasm). No per-platform UI forks.
**Rationale:** Write once, run everywhere in Kotlin; matches the validated `kmptest/` spike structure; shared UI, models, and Ktor API client eliminate cross-platform drift.
**Risk:** Compose Web (Wasm) is the youngest target — if it stalls, the Android/Desktop targets ship first and Web waits; no rework needed because UI is shared.

### 3.3 NLP as Internal Services, Not Separate Microservices
**Decision:** CAMeL Tools and Farasa run inside the FastAPI process or as lazy-loaded workers, not standalone services in v1.
**Rationale:** No need for independent scaling; smaller deployment surface.
**Upgrade path:** Extract to separate service if CPU contention becomes an issue.

### 3.4 Gold-Standard Corpus from corpus.quran.com
**Decision:** Pre-ingest the open dataset into PostgreSQL as the reference morphological store, rather than calling corpus.quran.com live.
**Rationale:** Reliability, speed (local SQL lookup beats external HTTP), and offline dev.

### 3.5 Sync NLP Over HTTP, Async for Batch
**Decision:** Single-word Sarf/Nahw requests are synchronous (user waits). Verse-level batch analysis (e.g., preparing learning-path lessons) runs in background jobs (Celery + Redis).
**Rationale:** Interactive features need immediate feedback; batch work doesn't.

---

## 4. API Design

Base URL: `/api/v1`

### 4.1 Authentication
| Method | Route | Description |
|--------|-------|-------------|
| POST | `/auth/register` | Create account (email, name, password) |
| POST | `/auth/login` | JWT access + refresh tokens |
| POST | `/auth/refresh` | Rotate refresh token |
| POST | `/auth/logout` | Revoke token(s) |
| GET | `/auth/me` | Current user profile |

### 4.2 Quran
| Method | Route | Description |
|--------|-------|-------------|
| GET | `/quran/surahs` | Surah list |
| GET | `/quran/surahs/{surah_id}` | Surah detail |
| GET | `/quran/surahs/{surah_number}/verses/{ayah_number}` | Single verse by surah:ayah with words + morphology |
| GET | `/quran/roots` | Roots ranked by occurrence count (min_count, pos_tag, surah_number filters; limit ≤ 500) |
| GET | `/quran/verses` | Paged verse list (surah_id, juz_number, page_number filters) |
| GET | `/quran/verses/{verse_id}` | Single verse with word-level data |
| GET | `/quran/search?q=` | Search: Arabic queries matched against normalized `text_imlaei`, Latin queries against `translation_en`; items carry `matched_field`; pagination capped at 50/page |

### 4.3 Sarf Engine
| Method | Route | Description |
|--------|-------|-------------|
| POST | `/morphology/analyze` | Body: `{"word": "..."}` → root, pattern, features, segmentation |
| GET | `/morphology/segment` | Clitic segmentation detail for a word |
| GET | `/morphology/forms` | Verb form information (Forms I–X) |
| GET | `/morphology/roots/{root}` | Quranic verses containing the root (concordance) |

> Note: the implemented module is mounted at `/morphology` (not `/sarf`). `/sarf/conjugate` is not implemented; conjugation tables are deferred.

### 4.4 Nahw Parser
| Method | Route | Description |
|--------|-------|-------------|
| POST | `/nahw/parse` | Body: `{"text":"...", "is_quranic": true, "parser": "camelparser2.0"|"farasa"}` → tokens with POS + dependencies + Nahw roles (`parser` optional; default `NAHW_DEFAULT_PARSER`) |
| GET | `/nahw/verse/{surah}:{ayah}` | Pre-analyzed annotation for a verse (from corpus) |

> Note: the implemented route is `/nahw/verse/{surah_number}/{ayah_number}`
> (slash form, consistent with `/quran/surahs/{n}/verses/{m}`). Each token
> carries `role_ar` (EQTB label verbatim), `role_key` (UI legend colour key),
> `role_en`, `dep_type` (raw EQTB relation), `irab` (مرفوع/منصوب/مجرور/مجزوم),
> `head_index` (head word position, see below),
> `head_surah_number` + `head_ayah_number` (the verse that position belongs to;
> `null` whenever `head_index <= 0`) and `sentence_index` (EQTB sentence
> grouping; one verse may contain several sentences, and a sentence may span
> verse boundaries).
>
> `head_index` uses two sentinels because word positions are 1-based: `-1` means
> there is no separate head word (the EQTB sentence root or a clitic attached to
> the same word), and `0` means the head is an elided element the corpus records
> as a placeholder (`(*)`, `word_id 0`), e.g. the `خبر` of `لا` in 2:2. Any value
> `>= 1` is the head's word position inside `head_surah_number:head_ayah_number`.
>
> EQTB sentences can span verses (838 of 11,693; 1,064 head edges), so
> `head_index` alone is ambiguous: 1:4 `مَٰلِكِ` heads to position 2 of 1:2,
> while position 2 of 1:4 is `يَوْمِ`. Clients must resolve a head as
> `(head_surah_number, head_ayah_number, head_index)` when the head verse is not
> the token's own verse. Populated 2026-10-26 (migration `ce4c019d30bb`): 53,648
> rows carry a head verse, 20,182 are `-1` and 3,599 are elided (`0`); every
> `head_index >= 1` resolves inside its own head verse (0 exceptions).
>
> `POST /nahw/parse` matches the corpus first (`source: "corpus"`): exact
> `text_uthmani`, then exact `text_imlaei`, then a diacritic-insensitive
> comparison of the stored `text_imlaei`. Text that matches more than one verse
> (271 verses share their exact text) returns `409` with the candidate
> `surah:ayah` list — the API never guesses which verse was meant. Text sent
> with `is_quranic: true` that is not in the corpus returns `404` instead of
> being machine-parsed. Everything else is sent to the selected Nahw parser
> sidecar: `camelparser2.0` (`NAHW_PARSER_URL`, CamelParser2.0 MLE+CATiB) or
> `farasa` (`NAHW_FARASA_PARSER_URL`, Farasa/ArabicRBGParser wrapper) behind the
> same `/health` + `/parse` contract; `parser` defaults to
> `NAHW_DEFAULT_PARSER`, and unknown values fail closed with `422`. Unreachable
> sidecar → `503`, malformed/empty payload → `502`. The backend normalizes
> CATiB/Farasa dep labels (`dep_label ---/--/_ -> ROOT`, `pos` from `ud=` where
> present) and maps roles to learner-facing Nahw labels; unknown labels map to
> `other` and are logged once. Machine-parsed output is labeled by parser name
> and is never presented as corpus gold.
>
> `GET /nahw/explain/{word_id}` (login required) returns a plain-language i'rab
> explanation grounded **only** in the stored `words` row, its
> `nahw_annotations` relation and the surrounding verse text/translation from the
> database. The prompt forbids inventing grammar or Quranic references, forbids
> generating Quranic text, and requires an explicit "data unavailable" answer for
> null fields. Gemini is called only through `app/services/llm_client.py`
> (`GEMINI_API_KEY`; install the optional `llm` extra); answers are cached
> in-process by `(word_id, language)`,
> where `language` follows `users.ui_lang` (`ur` → Urdu, otherwise English).

### 4.5 AI Tutor
| Method | Route | Description |
|--------|-------|-------------|
| POST | `/tutor/chat` | Body: `{"message":"...", "session_id"?, "reference"?}` → AI Tutor response |
| POST | `/tutor/chat/stream` | Same body, reply streamed as server-sent events |
| GET | `/tutor/sessions` | List user chat sessions |
| DELETE | `/tutor/sessions/{id}` | Delete history |

> All Tutor routes require auth. `POST /tutor/chat` checks the per-user daily
> limit (`TUTOR_DAILY_MESSAGE_LIMIT`, UTC day, 429) before anything else, loads
> only the caller's session (404 otherwise), builds the DB-only context
> (`app/services/tutor_context.py`), trims history to
> `TUTOR_HISTORY_MAX_TOKENS`, and stores both messages after a successful
> generation. The system prompt is the single constant `TUTOR_SYSTEM_PROMPT`
> in `app/services/tutor_prompts.py`. Quranic text is never taken from model
> output; returned citations must appear in the retrieved context and exist in
> the corpus, otherwise they are dropped.

> **Streaming (`POST /tutor/chat/stream`).** Same service, context, quota and
> storage as `/tutor/chat` — only the transport differs. Preflight failures
> (401, 404, 422, 429) return their normal HTTP status before the stream
> opens. The body is `text/event-stream` with three event types:
> `token` (`{"text": "…"}` per chunk), `done` (the full `TutorChatResponse`,
> `incomplete: false`) and `error` (`{"detail": "…", "incomplete": true}`),
> written by `format_sse_event` in `app/api/v1/tutor.py`. Streaming uses
> `LLMClient.stream` (`LLMStreamEvent` chunks; non-streaming backends fall
> back to one full-text event; Gemini uses
> `generate_content_stream`). The assistant row is stored whether the stream
> finishes or fails: partial text is kept, `chat_messages.incomplete`
> (migration `1df9dc99ec6d`) is set, and token counts stay null. A failed
> stream still stores the learner's question, so it counts toward the daily
> limit.

### 4.6 SRS
| Method | Route | Description |
|--------|-------|-------------|
| GET | `/srs/due` | Today's review cards (due) |
| POST | `/srs/review` | Submit rating per card (1=Again, 2=Hard, 3=Good, 4=Easy) |
| GET | `/srs/stats` | Streaks, counts, mastery summary |
| POST | `/srs/cards` | Add word to review (custom item) |
| DELETE | `/srs/cards/{card_id}` | Remove card |

> Note: per decision `docs/decisions/srs-design.md` (Option A), SRS uses a single
> `srs_cards` table + `srs_review_logs`, ratings 1–4 and terminal state `graduated`.
> Decks have their own `/decks` router. Suspend/unsuspend, exact undo, daily
> new-card limits (`SRS_DAILY_NEW_CARDS_LIMIT`) and review history with `new_state`
> are implemented (migration `c4d8e1f2a3b5`). Redis hot queues, audio, FSRS and
> retention evaluation remain deferred. See `docs/decisions/srs-design.md`.

### 4.7 Learning Path
| Method | Route | Description |
|--------|-------|-------------|
| GET | `/path/assess` | Fixed 20-question placement bank (5 per question type) |
| POST | `/path/assess` | Submit onboarding assessment answers → placement |
| GET | `/path/plan` | Current personalized curriculum with deterministic next word/root items |
| GET | `/path/lessons` | Lesson list with derived lock state (`?module=`, `?status=`) |
| GET | `/path/lessons/{id}` | Lesson content (409 when locked, 404 outside the level band) |
| POST | `/path/lessons/{id}/quiz` | Start a five-question lesson quiz; answers stay server-side |
| POST | `/path/quiz/{attempt_id}/submit` | Grade a lesson quiz, award XP, return mistakes as SRS cards |
| POST | `/path/lessons/{id}/complete` | Mark lesson complete, trigger unlock logic |
| GET | `/path/progress` | Counts + percent, module breakdown, XP/streak/last activity, next lesson, recent quizzes, learned word/root counts, chronological quiz scores, embedded SRS stats |

Implemented rules (2026-11-23/24):

- One lesson per root. Roots are ranked by total occurrences in `words`, tie-broken by
  root string; roots with fewer than 3 occurrences are excluded. Bands are beginner
  ranks 1–40, intermediate 41–120 and advanced 121–300. A user sees only their band.
- `user_lessons.status` is `not_started | in_progress | completed`. `locked` and
  `available` are derived from `lesson_prerequisites`; a lesson with all prerequisites
  completed is available (or in progress).
- Lesson quizzes contain five questions in the order `root`, `meaning`, `fill_blank`,
  `pos`, `root`; pass mark is 4/5. Distractors and all Arabic text come from corpus rows.
  `fill_blank` hides a token by stored position, never by editing verse text.
- Quiz generation stores the public questions and answer key server-side; the client
  receives no answer-bearing field and returns only chosen option ids. Submission grades
  server-side, stores one `QuizAnswer` per question with its explanation, and returns
  score, per-question results and created SRS card ids. A second submit returns 409;
  another user's attempt returns 404; an out-of-range choice returns 422.
- XP: +20 on first completion of a lesson, +2 per correct answer on a lesson's first
  submitted quiz attempt. Replays award 0 XP but still create SRS cards from mistakes.
- An active day (SRS review, quiz submit or lesson completion) updates
  `users.last_activity_date` and the UTC streak. Quiz mistakes create cards through
  `SRSService` in a per-lesson source deck named `Lesson: <title>`, deduped by
  `(user_id, deck_id, word_id, item_type)`.
- `/path/plan` returns `next_items`: individual corpus word/root items drawn from unlocked
  lessons in the user's level band. Order is deterministic — lesson sequence, lesson id,
  lesson-word sort order, then word id — and word ids already answered correctly in a
  submitted lesson quiz or already present in the user's SRS cards are excluded.
- `/path/progress` counts only the current level band. `recent_quizzes` is the 10 newest
  submitted lesson attempts, ordered by completion time (then id) descending.
  `quiz_scores_over_time` is every submitted lesson attempt in ascending completion order;
  `words_learned` is the number of distinct word ids answered correctly, `roots_learned` is
  the number of distinct non-placeholder roots on those words, and `srs` is the unmodified
  `SRSService.get_stats()` result. The top-level `streak_days` is taken from `srs`, so the
  day boundary matches SRS exactly. A user with no data receives empty lists/zero counts
  without an error.

### 4.8 Progress, Gamification & Leaderboard
| Method | Route | Description |
|--------|-------|-------------|
| GET | `/progress/badges` | Badge catalog with earned status |
| GET | `/progress/summary` | Real XP total, weekly XP buckets, streak, badges (from `xp_events` + `users`) |
| GET | `/progress/leaderboard?period=weekly\|all&limit=` | Active-user leaderboard; weekly from current UTC week `xp_events`, all-time from `users.xp`; current user included outside top N |
| GET | `/challenges/daily` | Deterministic corpus-derived daily challenge (word/verse/root options by DB ids) |
| POST | `/challenges/daily/complete` | Submit answer; idempotent per UTC day via `daily_challenge_completions` |

`summary` and `leaderboard` are best-effort cached (`cached_json`, per-user key, `CACHE_TTL_SECONDS`); PostgreSQL remains the source of truth. Badge awards queue an in-app notification non-committingly via `NotificationService.queue_badge_notification`; the caller commits the badge + notification together.

### 4.9 Notifications (in-app only)
| Method | Route | Description |
|--------|-------|-------------|
| GET | `/notifications/settings` | Get or create per-user channel settings (in-app default on, email/push off) |
| PATCH | `/notifications/settings` | Update `in_app_enabled`, `email_enabled`, `push_enabled`, `reminder_time` |
| GET | `/notifications?limit=&offset=` | Inbox with `total` and `unread_count` |
| POST | `/notifications/{id}/read` | Mark read (own rows only) |
| DELETE | `/notifications/{id}` | Delete (own rows only) |

Email/push flags are stored but no external delivery is implemented; no device permission is requested. Badge-earned notifications are idempotent by `(user_id, type, related_id)` and suppressed when `in_app_enabled` is false.

### 4.10 Admin / CMS
| Method | Route | Description |
|--------|-------|-------------|
| GET | `/admin/users?limit=&offset=` | Read-only user overview (never returns password hashes or tokens) |
| GET | `/admin/content/lessons?limit=&offset=` | Read-only lesson list including `visible` |
| PATCH | `/admin/content/lessons/{id}/visibility` | Toggle lesson visibility; writes audit row |
| GET | `/admin/audit?limit=&offset=` | Audit log of admin mutations |

All routes require `require_admin`. Registration ignores any client-supplied `role`; `scripts/create_admin.py` is the only supported admin creation/promotion path and refuses remote/prod URLs. Quranic corpus text and annotations have no admin edit route. Admin destinations are gallery-only in the client.

### 4.11 Response Envelope
All responses wrap with `{ "ok": true, "data": ..., "error": null }`. Errors use standard HTTP codes with `{ "ok": false, "data": null, "error": { "code": "...", "message": "..." } }`.

---

## 5. Database Schema (High-Level)

Full schema in **Backend Schema** document. Entities:

- `users` — id, email, name, password_hash, level, streak_days, xp, last_review_date, last_activity_date, created_at
- `refresh_tokens` — id, user_id, token_hash, expires_at, revoked
- `surahs` — id, number, name_ar, name_en, name_transliteration
- `verses` — id, surah_id, ayah_number, text_uthmani, text_imlaei, translation_en, translation_ur
- `words` — id, verse_id, position, token, diacritized, root, pattern, pos, morpheme_json
- `nahw_annotations` — id, verse_id, word_id, token_index, role, dep_type, head_index, head_surah_number, head_ayah_number, irab, sentence_index (from EQTB)
- `lessons` — id, title, level, module, sequence, root, content_json, est_minutes
- `lesson_prerequisites` — lesson_id, requires_lesson_id
- `lesson_words` — lesson_id, word_id, kind, sort_order
- `user_lessons` — user_id, lesson_id, status, completed_at, score
- `quiz_attempts` — user_id, lesson_id, kind, seed, questions_json, answer_key_json, status, score, total, completed_at
- `quiz_answers` — attempt_id, question_index, option_id, is_correct
- `srs_cards` — id, user_id, word_id, deck_id, item_type, front, back, hint, surah_number, ayah_number, state, ease_factor, interval_days, repetitions, lapses, due_date, last_reviewed_at, suspended
- `srs_review_logs` — id, card_id, user_id, rating, review_duration_ms, previous/new interval, previous/new ease_factor, previous/new state, reviewed_at, undone
- `decks` — id, user_id, name, is_default, created_at
- `bookmarks` — id, user_id, verse_id, note, collection, created_at, updated_at
- `xp_events` — id, user_id, amount, reason, related_id, created_at (single XP ledger)
- `badges` / `user_badges` — badge catalog (9 seeded) and per-user awards
- `daily_challenge_completions` — user_id, challenge_date, challenge_key, score, timestamps (unique per user/day)
- `chat_sessions` — id, user_id, title, created_at, updated_at
- `chat_messages` — id, session_id, role (user/assistant/system), content, citations_json, retrieved_verse_ids, model, prompt/completion token counts, incomplete, created_at
- `notification_settings` — user_id, in_app_enabled, email_enabled, push_enabled, reminder_time
- `notifications` — user_id, type, title, body, data_json, related_id, read_at, timestamps (unique per user/type/related_id)
- `admin_audit` — admin_id, action, target_type, target_id, details_json, created_at
- `assessment_attempts` — id, user_id, score, placed_level, completed_at

---

## 6. SRS Algorithm — SM-2 variant (as implemented)

Ratings are 1–4 and scheduling is server-authoritative
(`app/services/srs_service.py::_sm2_schedule`). Client sends only `{ card_id, rating }`.

### 6.1 Parameters
| Field | Initial | Update |
|-------|---------|--------|
| repetitions (n) | 0 | incremented on every submitted review, including a lapse |
| ease_factor (EF) | 2.5 | clamp [1.30, 3.00] |
| interval_days | 0 | per rules below |
| state | `new` | `new` → `learning` → `review` → `graduated`; Again returns any state to `learning` |

### 6.2 Rating → Update Rules
| Rating | Value | State `new`/`learning` | State `review` | EF |
|--------|-------|------------------------|----------------|----|
| Again | 1 | → `learning`, interval 1d | → `learning`, interval 1d | EF −= 0.20 (floor 1.30) |
| Hard | 2 | first success: 1d, `learning`; later: 2d, `review` | interval × 1.20, stays `review` | EF −= 0.15 |
| Good | 3 | first success: 1d, `learning`; later: 2d, `review` | interval × EF, stays `review` | EF unchanged |
| Easy | 4 | graduate immediately: 4d, → `review` | interval × EF × 1.30, stays `review` | EF += 0.10 (cap 3.00) |

EF adjustment in learning follows the SM-2 form `EF += 0.1 − (5−q)(0.08 + (5−q)·0.02)` with floor 1.30. Constants: graduating interval 1 day, easy graduating interval 4 days, easy bonus 1.30, hard multiplier 1.20, EF floor 1.30. Any resulting `review` interval greater than 21 days promotes the card to terminal `graduated`, which is excluded from the due queue and `due_now`.

### 6.3 Algorithm Steps
1. Fetch `srs_cards` where `state != 'graduated'` and `due_date <= now`, ordered by `due_date` ASC (oldest-first).
2. Present front → user recalls → reveal back (caller-supplied text plus corpus-derived root, pattern, POS, transliteration and example ayah when `word_id` is set).
3. User self-rates 1–4 (Again / Hard / Good / Easy).
4. Update EF, interval, repetitions, due_date, state per §6.2.
5. Append to `srs_review_logs` (with previous/new interval and EF, duration).
6. Update streak counters in `users` and gamification data.

> FSRS, suspension, undo, daily caps, deck-scoped queues and retention evaluation are explicitly deferred; see the L6 coverage tables in `docs/decisions/srs-design.md`.

---

## 7. NLP Integration Contracts

### 7.1 CAMeL Tools — Morphology
```python
from camel_tools.morphology.database import MorphologyDB
from camel_tools.morphology.analyzer import Analyzer

db = MorphologyDB.builtin_db()
analyzer = Analyzer(db)

analyses = analyzer.analyze(word)
# -> list of dicts with features: root, pattern, pos, asp, mod, gen, num, per
```

**Mapping to Nahw/Sarf model:**
- ``root`` → `words.root`
- ``pattern`` → `words.pattern`
- ``pos`` → `words.pos`
- verb tense/voice → `words.features_json`

### 7.2 Nahw Parser Sidecar — Dependency Parsing
**Supported options (same `/health` + `/parse` contract):**
- **CamelParser2.0** (default): `services/nahw_parser/`, MLE disambiguator + CATiB. Config: `NAHW_PARSER_URL`, `NAHW_PARSER_TIMEOUT_SECONDS`.
- **Farasa / ArabicRBGParser wrapper** (selectable): `services/farasa_nahw_parser/`. Config: `NAHW_FARASA_PARSER_URL`, `NAHW_DEFAULT_PARSER`. QCRI ArabicRBGParser is research-purpose only; jars/models are not vendored and require manual download/registration per the service README. The repo includes a fixture-tested normalizer and a real-jar smoke test that is skipped when artifacts are absent — do not claim end-to-end Farasa quality until real artifacts are installed and evaluated.

Backend selects parser via `POST /nahw/parse` `parser` (`camelparser2.0`|`farasa`), default `NAHW_DEFAULT_PARSER`. Corpus-first behavior is unchanged; machine-parsed output is labeled by parser name and never presented as corpus gold.

Example normalized payload:
```json
{
  "parser": "camelparser2.0",
  "tokens": [
    {"surface_form": "الطلاب", "lemma": "طالب", "pos": "NOUN", "dep_label": "SBJ", "head": 2, "features": "...", "sentence_index": 0}
  ]
}
```
**Mapping to Nahw roles:**
- `SUBJ` → فاعل
- `OBJ` → مفعول به
- Copular constructions → مبتدأ / خبر
- `NMOD` / modifiers → نعت
- Circumstantial → حال

### 7.3 Gemini — AI Tutor Prompt Contract
System prompt (base):

```
You are an expert Classical Arabic (Nahw & Sarf) tutor for the Quranic learning platform.
Rules:
1. Answer all grammar questions in Classical Arabic terminology (فاعل، مفعول، مبتدأ، خبر، etc.) with English glosses for beginners.
2. Always ground answers in Quranic verses. Cite surah:ayah. Never invent a Quranic reference.
3. Match explanation depth to learner level (beginner/intermediate/advanced).
4. When a learner is wrong, correct gently and re-explain with the rule.
5. Keep answers under 200 words unless asked to elaborate.
```

Context injection: user profile (level, weak areas, recent lessons) + conversation history.
The Quran block is retrieved by `app/services/tutor_context.py` from the database only
(verse text, translations, words, Nahw); it is capped by `TUTOR_CONTEXT_MAX_CHARS`
(referenced verse first) and never guesses: an unresolvable reference is stated as not
found in the corpus.

---

## 8. Data Ingestion Pipeline

### 8.1 Quranic Corpus Import (one-time)
Script: `scripts/ingest_quran.py`

1. Download verse text + translations from Quran.com API (or tanzil.net dataset).
2. Download corpus.quran.com dataset (TSV with tokens, roots, patterns, POS, morphology).
3. Normalize diacritics to Uthmanic standard.
4. Batch-insert into `surahs`, `verses`, `words`, `nahw_annotations`.
5. Validate: total words == 77,430; spot-check 1% against corpus.quran.com web UI.

### 8.2 Lesson Content Import
- Lessons authored as JSON (structure, exercises, quizzes) checked into repo `data/lessons/`.
- Prescriptive metadata: prerequisite lessons, level, module.

---

## 9. Rate Limiting & Caching

### 9.1 Rate Limits
Rate limiting is **out of scope** for the current build. No Redis counters,
`rl:*` keys or middleware are implemented; the table below remains a future
design note, not a live contract.

| Endpoint group | Planned limit |
|----------------|---------------|
| Auth | 20 req/min/IP |
| Sarf/Nahw | 30 req/min/user |
| Tutor chat | 60 req/min/user |
| Quran lookup | 300 req/min/user |
| Global API | 1000 req/min/IP |

### 9.2 Cache Strategy (implemented, cache-only)
`app/core/cache.py::CacheClient` is disabled by default (`CACHE_ENABLED=false`)
and degrades to a no-op on any Redis failure with one warning. Keys are prefixed
with `CACHE_KEY_PREFIX` (default `jawhar:`) and expire after `CACHE_TTL_SECONDS`
(default 300). Only read endpoints are cached; there are no session, SRS hot-queue
or rate-limit keys.

| Key pattern | TTL | Purpose |
|-------------|-----|---------|
| `quran:surahs[?query]` | `CACHE_TTL_SECONDS` | Surah list JSON, keyed by sorted query params |
| `quran:roots[?query]` | `CACHE_TTL_SECONDS` | Ranked roots JSON, keyed by sorted query params |
| `quran:verses[?query]` | `CACHE_TTL_SECONDS` | Verse list JSON, keyed by sorted query params |
| `progress:summary:{user_id}[?query]` | `CACHE_TTL_SECONDS` | Progress summary JSON, user-scoped |
| `progress:leaderboard:{user_id}[?query]` | `CACHE_TTL_SECONDS` | Leaderboard JSON, user-scoped (includes current user) |
| `quran:verse:{id}` | planned 24h | Verse + words JSON (not yet wired) |
| `sarf:{word}` | planned 24h | Morphology analysis result (not yet wired) |
| `nahw:{text-hash}` | planned 24h | Parse result (not yet wired) |
| `srs:due:{user_id}` | planned 30s | Hot review queue snapshot (deferred) |

---

## 10. Security Requirements

### 10.1 Authentication
- Passwords: bcrypt (cost 12), never stored plaintext
- Access token: JWT (HS256 or RS256), 15-min expiry
- Refresh token: opaque UUID stored hashed in `refresh_tokens`, 30-day expiry, rotation on use
- JWT claims: `sub` (user id), `iat`, `exp`, `type`

### 10.2 Authorization
- `require_admin` dependency enforces `user` vs `admin` on every `/admin` route.
- Resource ownership checks on all user-specific routes (SRS, chat, path, decks, notifications).
- Admin-only: read-only user/content/audit overview and lesson visibility toggles.
- Registration ignores any client-supplied `role`; `scripts/create_admin.py` is the
  only supported way to create/promote an admin and refuses remote/prod URLs.

### 10.3 Input Validation
- Pydantic models for all request bodies
- Arabic text sanitization (strip control chars, normalize alef/hamza forms)
- SQL injection prevented via parameterized ORM queries
- No arbitrary HTML in stored content (render via sanitized Compose text components)

### 10.4 LLM Safety
- Prompt injection guard: user messages wrapped with instruction boundaries
- Output content filter: reject tutor responses containing fabricated Quranic references (verify surah:ayah against corpus before display)

---

## 11. Testing Strategy

### 11.1 Unit Tests
- SM-2 scheduler (all rating paths, interval/EF edge cases)
- Nahw role mapping (Farasa dep → classical term)
- Morphology feature mapping (CAMeL dict → model)
- Auth (token issue/refresh/revoke)
- Validation rules

### 11.2 Integration Tests
- Ingest pipeline correctness (word counts, normalization)
- API contract tests (OpenAPI schema ↔ client types)
- Redis cache invalidation

### 11.3 Evaluation Scripts
- `evaluate_sarf.py`: seeded split-sample root accuracy with honest weak-`#` accounting
- `evaluate_tutor.py`: 30 fixed questions with DB anchors; no pass rate claimed without a real Gemini run
- `evaluate_srs.py`: retention/coverage evidence for the deferral decisions
- `evaluate_nahw.py`: role_key, raw dep label and head accuracy vs EQTB gold; calls sidecars directly so corpus-first mapping cannot leak gold. Both real baselines are currently `NOT MEASURED` (see `docs/evaluation/nahw-baseline.md`).

### 11.4 E2E
- Shared UI flow tests: Compose UI tests in `commonTest` + Android instrumented tests (auth → sarf → srs → tutor)
- Web (Wasm): Playwright against the compiled web target for the same core flows
- iOS: shared test run on simulator via the KMP test runner

---

## 12. Deployment

### 12.1 Environments
| Env | URL | Purpose |
|-----|-----|---------|
| dev | localhost | Local development |
| staging | staging.<domain> | Integration testing |
| prod | <domain> | Public release |

### 12.2 CI/CD Pipeline (GitHub Actions)
1. Lint (ruff) + type check (mypy) + unit tests on push
2. Build FastAPI Docker image
3. Migrate DB (alembic upgrade) on deploy
4. Deploy API to Cloud Run, web to Vercel
5. Smoke test: health + auth + sarf endpoint

### 12.3 Environment Variables
```
DATABASE_URL, REDIS_URL, JWT_SECRET, JWT_REFRESH_SECRET,
GEMINI_API_KEY, CAMEL_DB_PATH, FARASA_URL,
QURAN_API_BASE, ALLOWED_ORIGINS, SENTRY_DSN
```

---

## 13. Performance Budgets

| Operation | Budget |
|-----------|--------|
| Auth (login) | 200ms |
| Quran verse lookup | 200ms |
| Sarf analyze (CAMeL cold) | 2s |
| Sarf analyze (warm/cached) | 100ms |
| Nahw parse verse | 3s |
| Tutor first token | 1.5s |
| SRS queue fetch | 150ms |
| Dashboard load | 500ms |

---

## 14. Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| CAMeL Tools performance | High | Medium | Cache analyses; batch at ingest time |
| Farasa Java dependency | Medium | High | Wrap in sidecar REST; fallback to CAMeL parser |
| Gemini API cost/quota | Medium | Medium | Rate limits; caching; budget alerts |
| Farasa accuracy on Quranic | High | Medium | Use corpus.quran.com gold data for quranic verses; Farasa for free-text |
| corpus.quran.com license | Low | High | Verify license; cite source; educational use |
| Compose Web (Wasm) maturity | Medium | Medium | Android/Desktop ship first; Web is stretch target; shared UI means no rework |
| Quran text rendering bugs | Medium | High | Golden tests on RTL + diacritics rendering |

---

## 15. Open Technical Questions
1. Confirm Quran corpus license terms for redistribution.
2. Decide Madani vs Uthmanic script for base text.
3. Farasa service: bundle jar in repo vs Docker sidecar.
4. Gemini quota tier for production (free tier insufficient?).
5. CI minutes budget for GitHub Actions (self-host Docker runner?).