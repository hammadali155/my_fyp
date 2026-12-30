from __future__ import annotations

from collections import Counter, defaultdict

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.curriculum import CONCEPTS, ConceptSpec, WorkedRef
from app.models.curriculum import Concept, ConceptExample, ConceptPrerequisite
from app.models.quran import NahwAnnotation, Surah, Verse, Word
from app.services.curriculum_examples import CorpusWord, matches_verse, select_examples
from app.services.frequency_service import PLACEHOLDER_ROOT

logger = get_logger("services.curriculum_seed")

RARE_RANK = 1000


class CurriculumSeedError(ValueError):
    """The authored content does not match the stored corpus."""


async def _load_verses(db: AsyncSession) -> dict[int, list[CorpusWord]]:
    rows = (
        await db.execute(
            select(Word, NahwAnnotation, Verse.ayah_number, Surah.number)
            .join(Verse, Verse.id == Word.verse_id)
            .join(Surah, Surah.id == Verse.surah_id)
            .outerjoin(NahwAnnotation, NahwAnnotation.word_id == Word.id)
            .order_by(Word.verse_id, Word.position)
        )
    ).all()
    verses: dict[int, list[CorpusWord]] = defaultdict(list)
    for word, note, ayah, surah in rows:
        prefixes: set[str] = set()
        has_pronoun = False
        for segment in (word.features_json or {}).get("segments", []):
            features = str(segment.get("features", "")).split("|")
            if features[0] == "PREFIX":
                prefixes.add(features[1])
            elif features[0] == "SUFFIX" and features[1].startswith("PRON"):
                has_pronoun = True
        head = None
        if (
            note is not None
            and (note.head_index or 0) > 0
            and (note.head_surah_number, note.head_ayah_number) == (surah, ayah)
        ):
            head = note.head_index
        verses[word.verse_id].append(
            CorpusWord(
                id=word.id,
                verse_id=word.verse_id,
                position=word.position,
                text=word.text_uthmani,
                lemma=word.lemma,
                pos_tag=word.pos_tag,
                tense=word.tense,
                role=note.role if note else None,
                irab=note.irab if note else None,
                head_position=head,
                prefixes=frozenset(prefixes),
                has_pronoun=has_pronoun,
            )
        )
    return dict(verses)


def lemma_rarity(verses: dict[int, list[CorpusWord]]) -> dict[str, float]:
    counts = Counter(
        word.lemma
        for verse in verses.values()
        for word in verse
        if word.lemma and word.lemma != PLACEHOLDER_ROOT
    )
    ranked = sorted(counts, key=lambda lemma: (-counts[lemma], lemma))
    return {
        lemma: round(min(rank, RARE_RANK) / RARE_RANK, 3)
        for rank, lemma in enumerate(ranked, start=1)
    }


def _resolve(ref: WorkedRef, words: dict[tuple[int, int, int], CorpusWord]) -> dict[str, object]:
    place = f"{ref.surah}:{ref.ayah} word {ref.position}"
    word = words.get((ref.surah, ref.ayah, ref.position))
    if word is None:
        raise CurriculumSeedError(f"{place} has no verified corpus word")
    for name, value in ref.expect.items():
        found = getattr(word, name)
        if found != value:
            raise CurriculumSeedError(f"{place}: expected {name}={value}, corpus has {found}")
    return {"word_id": word.id, "verse_id": word.verse_id, "note": ref.note}


def _apply(concept: Concept, spec: ConceptSpec, sequence: int, worked: list[dict[str, object]]) -> None:
    concept.title = spec.title
    concept.title_ar = spec.title_ar
    concept.strand = spec.strand
    concept.sequence = sequence
    concept.summary = spec.summary
    concept.reviewed_by = spec.reviewed_by
    concept.review_status = "approved" if spec.reviewed_by else "draft"
    concept.content_json = {
        "rule": [{"heading": heading, "body": body} for heading, body in spec.rule],
        "prompt": spec.prompt,
        "explanation": spec.explanation,
        "labels": spec.labels,
        "worked": worked,
    }


async def seed_curriculum(
    db: AsyncSession, specs: tuple[ConceptSpec, ...] = CONCEPTS
) -> dict[str, int]:
    """Create or refresh concepts and their corpus examples; the caller commits."""
    verses = await _load_verses(db)
    rarity = lemma_rarity(verses)
    rows = (
        await db.execute(
            select(Verse.id, Surah.number, Verse.ayah_number, Verse.text_uthmani).join(
                Surah, Surah.id == Verse.surah_id
            )
        )
    ).all()
    refs = {verse_id: (surah, ayah) for verse_id, surah, ayah, _ in rows}
    verified = [
        verses[verse_id]
        for verse_id, _, ayah, text in rows
        if verse_id in verses and matches_verse(verses[verse_id], text, ayah == 1)
    ]
    logger.info("%d of %d verses have verified word texts", len(verified), len(rows))
    by_place = {
        (*refs[word.verse_id], word.position): word for verse in verified for word in verse
    }
    verse_rarity = {
        verse_id: {word.lemma: rarity[word.lemma] for word in verse if word.lemma in rarity}
        for verse_id, verse in verses.items()
    }
    difficulty = {
        verse_id: sum(values.values()) / max(len(values), 1)
        for verse_id, values in verse_rarity.items()
    }

    existing = {
        concept.slug: concept for concept in (await db.execute(select(Concept))).scalars()
    }
    concepts: dict[str, Concept] = {}
    result: dict[str, int] = {}
    for sequence, spec in enumerate(specs, start=1):
        worked = [_resolve(ref, by_place) for ref in spec.worked]
        concept = existing.get(spec.slug) or Concept(slug=spec.slug)
        _apply(concept, spec, sequence, worked)
        db.add(concept)
        await db.flush()
        concepts[spec.slug] = concept

        shown = {item["word_id"] for item in worked}
        examples = [
            example
            for example in select_examples(spec.slug, verified, difficulty)
            if example.word_id not in shown
        ]
        await db.execute(delete(ConceptExample).where(ConceptExample.concept_id == concept.id))
        db.add_all(
            [
                ConceptExample(
                    concept_id=concept.id,
                    verse_id=example.verse_id,
                    word_id=example.word_id,
                    context_word_id=example.context_word_id,
                    answer=example.answer,
                    option_word_ids=list(example.option_word_ids),
                    lemma_rarity=verse_rarity[example.verse_id],
                )
                for example in examples
            ]
        )
        result[spec.slug] = len(examples)

    ids = [concept.id for concept in concepts.values()]
    await db.execute(delete(ConceptPrerequisite).where(ConceptPrerequisite.concept_id.in_(ids)))
    db.add_all(
        [
            ConceptPrerequisite(
                concept_id=concepts[spec.slug].id, requires_concept_id=concepts[slug].id
            )
            for spec in specs
            for slug in spec.requires
        ]
    )
    await db.flush()
    logger.info("Seeded %d concepts with %d examples", len(concepts), sum(result.values()))
    return result
