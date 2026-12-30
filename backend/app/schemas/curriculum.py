from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ConceptStatus = Literal["locked", "available", "in_progress", "mastered"]


class ConceptCard(BaseModel):
    slug: str
    title: str
    title_ar: str
    strand: str
    sequence: int
    summary: str
    status: ConceptStatus
    mastery: float = Field(ge=0, le=1)
    attempts: int
    requires: list[str]
    review_status: str


class ConceptListResponse(BaseModel):
    concepts: list[ConceptCard]
    mastered: int
    total: int
    next_concept: str | None


class RuleSection(BaseModel):
    heading: str
    body: str


class VerseWord(BaseModel):
    word_id: int
    text_uthmani: str


class CurriculumVerse(BaseModel):
    surah_number: int
    ayah_number: int
    text_uthmani: str
    translation_en: str | None
    words: list[VerseWord]


class WorkedExample(BaseModel):
    word_id: int
    word_text: str
    note: str
    verse: CurriculumVerse


class ConceptDetailResponse(ConceptCard):
    rule: list[RuleSection]
    worked_examples: list[WorkedExample]


class ExerciseOption(BaseModel):
    id: str
    text: str


class ExerciseItem(BaseModel):
    id: int
    prompt: str
    highlight_word_id: int | None
    verse: CurriculumVerse
    options: list[ExerciseOption]


class PracticeResponse(BaseModel):
    concept: str
    exercises: list[ExerciseItem]


class ExerciseAnswerRequest(BaseModel):
    option_id: str = Field(..., min_length=1, max_length=50)


class ExerciseAnswerResponse(BaseModel):
    exercise_id: int
    correct: bool
    correct_option_id: str
    explanation: str
    mastery: float
    attempts: int
    mastered: bool
    xp_awarded: int
    unlocked: list[str]


class SurahGoalResponse(BaseModel):
    surah_number: int
    name_arabic: str
    name_transliteration: str
    verses: list[CurriculumVerse]
    concepts: list[ConceptCard]
    mastered: int
    total: int
    next_concept: str | None
