# Backend Schema Document

## AI-Powered Classical Arabic & Quranic Learning Platform

**Version:** 1.0  
**Date:** 2026-03-25  
**Author:** Meher Ali (FA23-BCS-059)  
**Status:** Draft

---

## 1. Overview

PostgreSQL 15+ is the single source of truth. Redis holds sessions, hot SRS queues, and NLP result caches (no Redis persistence for canonical data).

All tables use:
- `BIGSERIAL` / `BIGINT` primary keys
- `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- `updated_at TIMESTAMPTZ NOT NULL DEFAULT now()` updated by trigger where noted

Naming: `snake_case`. FKs: `{table}_id`.

---

## 2. Entity-Relationship Overview

```
users 1───n refresh_tokens
users 1───n srs_cards  n───1 words
users 1───n srs_review_logs  n───1 srs_cards
users 1───n chat_sessions  n───1 chat_messages
users 1───n user_lessons  n───1 lessons
lessons n───n lessons (prerequisites via lesson_prerequisites)
lessons 1───n lesson_words  n───1 words
users 1───n quiz_attempts  n───1 quiz_answers
users 1───n assessment_attempts
surahs 1───n verses 1───n words
words 1───n nahw_annotations (1:1 per word in corpus, but kept separate for flexibility)
users 1───n user_weak_areas  n───1 concept_tags
```

---

## 3. Tables (DDL)

### 3.1 Auth & Users

```sql
CREATE TABLE users (
    id               BIGSERIAL PRIMARY KEY,
    email            TEXT UNIQUE NOT NULL,
    name             TEXT NOT NULL,
    password_hash    TEXT NOT NULL,
    role             TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user','admin')),
    native_lang      TEXT NOT NULL DEFAULT 'en',
    ui_lang          TEXT NOT NULL DEFAULT 'en',
    level            TEXT NOT NULL DEFAULT 'beginner' CHECK (level IN ('beginner','intermediate','advanced')),
    learning_goal    TEXT,                  -- understand_quran | grammar | vocabulary
    streak_days      INTEGER NOT NULL DEFAULT 0,
    last_review_date DATE,
    last_activity_date DATE,               -- L1: UTC active day for path/quiz/SRS
    xp               INTEGER NOT NULL DEFAULT 0,
    is_active        BOOLEAN NOT NULL DEFAULT true,
    onb_complete     BOOLEAN NOT NULL DEFAULT false,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE refresh_tokens (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_refresh_user ON refresh_tokens(user_id);
CREATE INDEX idx_refresh_hash ON refresh_tokens(token_hash);
```

### 3.2 Quran Corpus

```sql
CREATE TABLE surahs (
    id               INTEGER PRIMARY KEY,          -- 1..114, matches mushaf number
    number           INTEGER NOT NULL UNIQUE,
    name_arabic      TEXT NOT NULL,
    name_translit    TEXT NOT NULL,
    name_english     TEXT NOT NULL,
    revelation_place TEXT CHECK (revelation_place IN ('meccan','medinan')),
    verse_count      INTEGER NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE verses (
    id              BIGSERIAL PRIMARY KEY,
    surah_id        INTEGER NOT NULL REFERENCES surahs(id),
    ayah_number     INTEGER NOT NULL,
    text_uthmani    TEXT NOT NULL,            -- full diacritics (Uthmanic)
    text_imlaei     TEXT,                     -- simplified spelling
    translation_en  TEXT,
    translation_ur  TEXT,
    word_count      INTEGER NOT NULL,
    UNIQUE (surah_id, ayah_number)
);
CREATE INDEX idx_verses_surah ON verses(surah_id);

CREATE TABLE words (
    id             BIGSERIAL PRIMARY KEY,
    verse_id       BIGINT NOT NULL REFERENCES verses(id) ON DELETE CASCADE,
    position       INTEGER NOT NULL,          -- 1-based position within ayah
    token          TEXT NOT NULL,             -- undiacritized form
    token_diacritized TEXT NOT NULL,          -- with harakaat
    root           TEXT NOT NULL,             -- three letters
    pattern        TEXT,                      -- morphological pattern / bab
    pos            TEXT,                      -- part of speech (from corpus tagging)
    gender          TEXT,
    number         TEXT,
    person          TEXT,
    tense          TEXT,                      -- past/present/imperative for verbs
    voice          TEXT,                      -- active/passive
    features_json  JSONB,                     -- raw CAMeL/corpus features (cat, lex, form_gen, etc.)
    lemma          TEXT,
    UNIQUE (verse_id, position)
);
CREATE INDEX idx_words_verse ON words(verse_id);
CREATE INDEX idx_words_root ON words(root);
CREATE INDEX idx_words_token ON words(token);

CREATE TABLE nahw_annotations (
    id           BIGSERIAL PRIMARY KEY,
    verse_id     BIGINT NOT NULL REFERENCES verses(id) ON DELETE CASCADE,
    word_id      BIGINT REFERENCES words(id) ON DELETE SET NULL,
    token_index  INTEGER NOT NULL,            -- position
    role         TEXT,                        -- فاعل / مفعول به / مبتدأ / خبر / نعت / حرف جر / ...
    dep_type     TEXT,                        -- raw dependency type (nsubj, dobj, ...)
    head_index   INTEGER,                     -- head word position; -1 = no separate head, 0 = elided head
    head_surah_number INTEGER,                -- verse the head position belongs to (NULL when head_index <= 0)
    head_ayah_number  INTEGER,                --         "          (NULL when head_index <= 0)
    irab         TEXT,                        -- grammatical case (رفع/نصب/جر/جزم)
    sentence_index INTEGER,                   -- EQTB sentence id (may span verses)
    UNIQUE (verse_id, token_index)
);
CREATE INDEX idx_nahw_verse ON nahw_annotations(verse_id);
```

### 3.3 Knowledge & Curriculum

```sql
CREATE TABLE concept_tags (
    id         SERIAL PRIMARY KEY,
    slug       TEXT UNIQUE NOT NULL,          -- e.g. 'nouns-gender', 'verbal-sentence', 'fa'il'
    label_en   TEXT NOT NULL,
    label_ar   TEXT NOT NULL,
    module     TEXT NOT NULL CHECK (module IN ('sarf','nahw','vocabulary','balaghah'))
);

CREATE TABLE lessons (
    id           BIGSERIAL PRIMARY KEY,
    title        TEXT NOT NULL,
    module       TEXT NOT NULL CHECK (module IN ('sarf','nahw','vocabulary')),
    level        TEXT NOT NULL CHECK (level IN ('beginner','intermediate','advanced')),
    sequence     INTEGER NOT NULL,            -- L1: root rank within the level band
    root         TEXT,                        -- L1: one lesson per Quranic root
    content_json JSONB NOT NULL,              -- sections: theory, examples, exercises, quiz
    est_minutes  INTEGER NOT NULL DEFAULT 15,
    UNIQUE (module, level, sequence)
);
CREATE INDEX idx_lessons_level_sequence ON lessons(level, sequence);

CREATE TABLE lesson_prerequisites (
    lesson_id           BIGINT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    requires_lesson_id  BIGINT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    PRIMARY KEY (lesson_id, requires_lesson_id)
);

CREATE TABLE lesson_concept_tags (
    lesson_id  BIGINT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    concept_id INTEGER NOT NULL REFERENCES concept_tags(id) ON DELETE CASCADE,
    PRIMARY KEY (lesson_id, concept_id)
);

CREATE TABLE lesson_words (
    id          BIGSERIAL PRIMARY KEY,
    lesson_id   BIGINT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    word_id     BIGINT NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL DEFAULT 'form',
    sort_order  INTEGER NOT NULL DEFAULT 0,
    UNIQUE (lesson_id, word_id, kind)
);
CREATE INDEX idx_lesson_words_lesson ON lesson_words(lesson_id);

CREATE TABLE user_lessons (
    id           BIGSERIAL PRIMARY KEY,
    user_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    lesson_id    BIGINT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    status       TEXT NOT NULL DEFAULT 'not_started' CHECK (status IN ('not_started','in_progress','completed')),
    score        NUMERIC(5,2),                -- 0-100
    completed_at TIMESTAMPTZ,
    UNIQUE (user_id, lesson_id)
);
CREATE INDEX idx_user_lessons_user ON user_lessons(user_id);

CREATE TABLE assessment_attempts (
    id           BIGSERIAL PRIMARY KEY,
    user_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    score        INTEGER NOT NULL,            -- raw points
    placed_level TEXT NOT NULL CHECK (placed_level IN ('beginner','intermediate','advanced')),
    answers_json JSONB NOT NULL,              -- per-question responses
    completed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_assess_user ON assessment_attempts(user_id);

CREATE TABLE quiz_attempts (
    id               BIGSERIAL PRIMARY KEY,
    user_id          BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    lesson_id        BIGINT REFERENCES lessons(id) ON DELETE CASCADE,
    kind             TEXT NOT NULL DEFAULT 'lesson' CHECK (kind IN ('lesson','assessment')),
    seed             INTEGER NOT NULL,
    questions_json   JSONB NOT NULL,
    answer_key_json  JSONB NOT NULL,
    status           TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','submitted')),
    score            INTEGER,
    total            INTEGER NOT NULL,
    completed_at     TIMESTAMPTZ,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_quiz_attempts_user ON quiz_attempts(user_id);
CREATE INDEX idx_quiz_attempts_lesson ON quiz_attempts(lesson_id);

CREATE TABLE quiz_answers (
    id              BIGSERIAL PRIMARY KEY,
    attempt_id      BIGINT NOT NULL REFERENCES quiz_attempts(id) ON DELETE CASCADE,
    question_index  INTEGER NOT NULL,
    option_id       TEXT NOT NULL,
    is_correct      BOOLEAN NOT NULL,
    explanation     TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (attempt_id, question_index)
);
CREATE INDEX idx_quiz_answers_attempt ON quiz_answers(attempt_id);

CREATE TABLE user_weak_areas (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    concept_id INTEGER NOT NULL REFERENCES concept_tags(id) ON DELETE CASCADE,
    weight     NUMERIC(5,2) NOT NULL DEFAULT 1.0,  -- normalized failing frequency
    last_seen  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, concept_id)
);
```

> L1–L4 implementation (2026-11-23/24): `lessons.root`, `lesson_words`,
> `quiz_attempts`, `quiz_answers.explanation` and `users.last_activity_date` are
> live via migrations `4521c5f0faf9`, `1e87e444a611`, `773c5ce44f99`,
> `1107abd0700a` and `b7224c79c2f2`. `concept_tags`, `lesson_concept_tags` and
> `user_weak_areas` above remain target-schema items, not created by the L1–L4
> migrations. Quiz generation keeps questions and the answer key server-side; submit
> stores one explanation-bearing answer per question. Wrong quiz answers create cards
> through `SRSService` in a source deck named `Lesson: <title>`; the partial unique
> index `uq_srs_cards_user_deck_word_type` dedupes rows with non-null `word_id` and
> `deck_id`.

### 3.4 SRS / Spaced Repetition

> Per `docs/decisions/srs-design.md` (Option A): a single `srs_cards` table plus
> `srs_review_logs`; ratings 1–4; state progression `new → learning → review → graduated`
> with `graduated` terminal and excluded from the due queue. A `decks` table groups
> cards via `srs_cards.deck_id`. Migration `af458d94019b` adds the named
> `ck_srs_cards_state` and `ck_srs_review_logs_rating` CHECK constraints;
> migration `c4d8e1f2a3b5` adds `srs_cards.suspended` and `srs_review_logs.undone`
> plus exact-undo snapshot columns. FSRS, audio, retention evaluation and Redis
> hot queues remain deferred.

```sql
CREATE TABLE srs_cards (
    id            BIGSERIAL PRIMARY KEY,
    user_id       BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    word_id       BIGINT REFERENCES words(id) ON DELETE SET NULL,
    item_type     TEXT NOT NULL DEFAULT 'root',   -- root | vocabulary | verse_fill_blank | grammar_rule
    deck_id       BIGINT REFERENCES decks(id) ON DELETE CASCADE,
    front         TEXT NOT NULL,
    back          TEXT NOT NULL,
    hint          TEXT,
    surah_number  INTEGER,
    ayah_number   INTEGER,
    state         TEXT NOT NULL DEFAULT 'new' CHECK (state IN ('new','learning','review','graduated')),
    repetitions   INTEGER NOT NULL DEFAULT 0,
    ease_factor   NUMERIC(4,2) NOT NULL DEFAULT 2.50,
    interval_days INTEGER NOT NULL DEFAULT 0,
    lapses        INTEGER NOT NULL DEFAULT 0,
    due_date      TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_reviewed_at TIMESTAMPTZ,
    suspended     BOOLEAN NOT NULL DEFAULT false,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_srs_cards_user_due ON srs_cards(user_id, due_date);
CREATE INDEX idx_srs_cards_user_state ON srs_cards(user_id, state);
CREATE INDEX idx_srs_cards_deck_id ON srs_cards(deck_id);
CREATE UNIQUE INDEX uq_srs_cards_user_deck_word_type
    ON srs_cards(user_id, deck_id, word_id, item_type)
    WHERE word_id IS NOT NULL AND deck_id IS NOT NULL;

CREATE TABLE srs_review_logs (
    id           BIGSERIAL PRIMARY KEY,
    card_id      BIGINT NOT NULL REFERENCES srs_cards(id) ON DELETE CASCADE,
    user_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    rating       INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 4),
    review_duration_ms INTEGER,
    previous_interval_days INTEGER NOT NULL DEFAULT 0,
    new_interval_days      INTEGER NOT NULL DEFAULT 0,
    previous_ease_factor   NUMERIC(4,2) NOT NULL DEFAULT 2.50,
    new_ease_factor        NUMERIC(4,2) NOT NULL DEFAULT 2.50,
    previous_state         TEXT,
    new_state              TEXT,
    previous_due_date      TIMESTAMPTZ,
    previous_repetitions   INTEGER,
    previous_lapses        INTEGER,
    undone       BOOLEAN NOT NULL DEFAULT false,
    reviewed_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_srs_logs_user_reviewed ON srs_review_logs(user_id, reviewed_at);
CREATE INDEX idx_srs_logs_card ON srs_review_logs(card_id);
```

### 3.5 AI Tutor

```sql
CREATE TABLE chat_sessions (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title      TEXT NOT NULL DEFAULT 'New session',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_sessions_user ON chat_sessions(user_id);

CREATE TABLE chat_messages (
    id         BIGSERIAL PRIMARY KEY,
    session_id BIGINT NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role       TEXT NOT NULL CHECK (role IN ('user','assistant','system')),
    content    TEXT NOT NULL,
    source_verse_ids BIGINT[],                  -- optionally cited verses (validated)
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_messages_session ON chat_messages(session_id);
```

### 3.6 Gamification, Notifications & Admin

```sql
CREATE TABLE xp_events (
    id          BIGSERIAL PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    amount      INTEGER NOT NULL,
    reason      TEXT NOT NULL,                  -- srs_review, srs_review_undo, lesson, quiz, challenge
    related_id  INTEGER,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- Single XP ledger; weekly XP and leaderboard derive from this table while users.xp is the all-time total.

CREATE TABLE badges (
    id      SERIAL PRIMARY KEY,
    slug    TEXT UNIQUE NOT NULL,
    label   TEXT NOT NULL,
    icon    TEXT,
    criteria_json JSONB NOT NULL               -- e.g. {"type":"streak","value":7}
);
-- 9 seeded slugs: first_review, streak_7, reviews_100, cards_mastered_50,
-- first_custom_deck, first_lesson, perfect_quiz, weekly_xp_100, challenge_3.

CREATE TABLE user_badges (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    badge_id   INTEGER NOT NULL REFERENCES badges(id) ON DELETE CASCADE,
    earned_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, badge_id)
);

CREATE TABLE daily_challenge_completions (
    id             BIGSERIAL PRIMARY KEY,
    user_id        BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    challenge_date DATE NOT NULL,
    challenge_key  TEXT NOT NULL,
    score          INTEGER NOT NULL CHECK (score BETWEEN 0 AND 1),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, challenge_date)
);
-- Challenge content is generated deterministically from corpus rows by DB id; no invented references.

CREATE TABLE notification_settings (
    id              BIGSERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    in_app_enabled  BOOLEAN NOT NULL DEFAULT true,
    email_enabled   BOOLEAN NOT NULL DEFAULT false,
    push_enabled    BOOLEAN NOT NULL DEFAULT false,
    reminder_time   VARCHAR(5),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id)
);
-- Email/push flags are stored but no external delivery is implemented.

CREATE TABLE notifications (
    id          BIGSERIAL PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type        VARCHAR(50) NOT NULL,
    title       VARCHAR(200) NOT NULL,
    body        TEXT NOT NULL,
    data_json   JSONB NOT NULL DEFAULT '{}',
    related_id  INTEGER,
    read_at     TIMESTAMPTZ,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, type, related_id)
);
-- Badge-earned notifications are idempotent and suppressed when in_app_enabled is false.

CREATE TABLE admin_audit (
    id           BIGSERIAL PRIMARY KEY,
    admin_id     BIGINT NOT NULL REFERENCES users(id),
    action       TEXT NOT NULL,
    target_type  TEXT NOT NULL,
    target_id    INTEGER,
    details_json JSONB NOT NULL DEFAULT '{}',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- Written only by admin mutation routes (currently lesson visibility toggle).
```

---

## 4. Indexing Strategy

| Table | Index | Rationale |
|-------|-------|-----------|
| verses | (surah_id, ayah_number) UNIQUE | primary lookup |
| words | verse_id | join words→ayah |
| words | root | root-occurrence search (Sarf) |
| words | token | exact vocab lookups |
| nahw_annotations | verse_id | verse annotation fetch |
| srs_cards | (user_id, due_date) | SRS due queue |
| srs_cards | (user_id, state) | state filters |
| srs_review_logs | (user_id, reviewed_at) | streak / retention stats |
| chat_messages | session_id | chat history fetch |
| refresh_tokens | token_hash | refresh validation |
| user_lessons | user_id | progress queries |

---

## 5. Query Patterns (Sample)

### Due review cards for a user
```sql
SELECT *
FROM srs_cards
WHERE user_id = $1
  AND due_date <= now()
  AND state != 'graduated'
ORDER BY due_date ASC, repetitions ASC
LIMIT 100;
```

### Root occurrences (Sarf)
```sql
SELECT v.surah_id, v.ayah_number, w.token_diacritized, w.position
FROM words w
JOIN verses v ON v.id = w.verse_id
WHERE w.root = $1
ORDER BY v.surah_id, v.ayah_number, w.position;
```

### Verse annotation (Nahw)
```sql
SELECT w.id, w.position, w.token_diacritized, w.root, w.pattern, w.pos,
       n.role, n.dep_type, n.head_index, n.head_surah_number, n.head_ayah_number,
       n.irab, n.sentence_index
FROM words w
LEFT JOIN nahw_annotations n ON n.verse_id = w.verse_id AND n.token_index = w.position
WHERE w.verse_id = $1
ORDER BY w.position;
```

### Unlock eligible lessons for a user
```sql
WITH completed AS (
  SELECT lesson_id FROM user_lessons
  WHERE user_id = $1 AND status = 'completed'
)
SELECT l.id, l.title, l.module, l.level, l.sequence
FROM lessons l
WHERE NOT EXISTS (
  SELECT 1 FROM lesson_prerequisites p
  WHERE p.lesson_id = l.id AND p.requires_lesson_id NOT IN (SELECT * FROM completed)
)
AND l.id NOT IN (SELECT * FROM completed)
ORDER BY l.level, l.module, l.sequence;
```

### Weak-area concepts feeding SRS
```sql
SELECT w.concept_id, c.slug, c.label_ar, w.weight
FROM user_weak_areas w
JOIN concept_tags c ON c.id = w.concept_id
WHERE w.user_id = $1 AND w.weight >= 0.5
ORDER BY w.weight DESC;
```

---

## 6. SM-2 Scheduler Implementation Contract

Server-side (authoritative). Client sends only `{ card_id, rating }` with rating
1=Again, 2=Hard, 3=Good, 4=Easy. Matches `app/services/srs_service.py`.

```python
def sm2_update(card, rating: int):
    ef = float(card.ease_factor)
    interval = card.interval_days
    if rating == 1:  # Again — lapse
        card.state = 'learning'
        interval = 1
        ef = max(ef - 0.20, 1.30)
        card.lapses += 1
    elif card.state in ('new', 'learning'):
        if rating == 4:  # Easy — graduate immediately (4d, review)
            interval = 4
            card.state = 'review'
        elif card.repetitions == 0:
            interval = 1
            card.state = 'learning'
        else:
            interval = 2
            card.state = 'review'
        ef = max(ef + (0.1 - (5 - rating) * (0.08 + (5 - rating) * 0.02)), 1.30)
    else:  # review
        if rating == 2:    # Hard
            interval = max(1, round(interval * 1.20))
            ef = max(ef - 0.15, 1.30)
        elif rating == 3:  # Good
            interval = max(1, round(interval * ef))
        else:              # Easy
            interval = max(1, round(interval * ef * 1.30))
            ef = min(ef + 0.10, 3.00)
    card.repetitions += 1  # every review counts
    card.ease_factor = round(ef, 4)
    card.interval_days = interval
    card.due_date = now + timedelta(days=interval)
```

Status rule: `new` → `learning` at first review → `review` on successful graduation
→ `graduated` (terminal mastered state, equivalent of the old `mastered`) when a
resulting `review` interval exceeds 21 days. `graduated` cards are excluded from
the due queue and from `due_now`.

> FSRS is deferred; see `docs/decisions/srs-design.md`.

---

## 7. Redis Keys

Redis is an optional, best-effort read cache; PostgreSQL remains the only source
of truth. The client is disabled by default (`CACHE_ENABLED=false`), prefixes all
keys with `CACHE_KEY_PREFIX` (default `jawhar:`), and uses `CACHE_TTL_SECONDS`
(default 300). Any connection/command failure disables caching for the process
with a single warning. No session, hot-queue, context or rate-limit keys exist.

| Key pattern | Type | TTL | Status | Purpose |
|-------------|------|-----|--------|---------|
| `quran:surahs[?query]` | string JSON | `CACHE_TTL_SECONDS` | implemented | Surah list, keyed by sorted query params |
| `quran:roots[?query]` | string JSON | `CACHE_TTL_SECONDS` | implemented | Ranked roots, keyed by sorted query params |
| `quran:verses[?query]` | string JSON | `CACHE_TTL_SECONDS` | implemented | Verse list, keyed by sorted query params |
| `progress:summary:{user_id}[?query]` | string JSON | `CACHE_TTL_SECONDS` | implemented | Progress summary, user-scoped |
| `progress:leaderboard:{user_id}[?query]` | string JSON | `CACHE_TTL_SECONDS` | implemented | Leaderboard, user-scoped |
| `quran:verse:{verse_id}` | string JSON | planned 24h | deferred | Verse + words + annotation bundle |
| `sarf:{word}` | string JSON | planned 24h | deferred | Morphology result |
| `nahw:{hash(text)}` | string JSON | planned 24h | deferred | Parse result |
| `srs:due:{user_id}` | set | planned 30s | deferred | Hot due-card ids |
| `rl:{route}:{user_id}` | counter | window | out of scope | Rate limiting |

---

## 8. Migrations & Versioning

- Alembic is the migration tool; one migration file per change.
- Migrations are linear, forward-only in review; squash at release if messy.
- All DDL lives in migrations, NOT hand-applied.
- Seed data (`surahs`, `verses`, `words`, corpus annotations, lessons, concept_tags, badges) versioned as reproducible seed scripts with a `seed_version` marker row.

---

## 9. Constraints & Integrity Rules

1. `cards.word_id` must reference an existing corpus word → ensures Quranic grounding.
2. Nahw roles restricted to a canonical set + free-text fallback `dep_type` kept raw.
3. `users.email` unique; soft-delete via `is_active`, never hard-delete historically.
4. Rating values: `srs_review_logs.rating` ∈ 1..4 (1 Again, 2 Hard, 3 Good, 4 Easy) — enforce CHECK.
5. `users.last_review_date` updated in the same transaction as the review to keep streak consistent.
6. Prerequisite graph must be acyclic — enforced by test, not DB (self-ref FK can't cycle-guard).

---

## 10. Open Schema Questions
1. Keep `nahw_annotations` separate from `words` or merge into `words`? Current design favors separation (corpus raw data isolated from derived fields).
2. Add nullable `parent_ayah` self-ref on `verses` for multi-ayah spans later? (defer)
3. `card_reviews.response_ms` nullable — keep or drop? (keep, enables retention analysis)
4. Do we need `quran_versions` table (Hafs/Warsh pressing) now? Defer — Hafs only in v1.