from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

_HEAD_INDEX_DESCRIPTION = (
    "Head word position: >= 1 means the head's position in the verse named by "
    "head_surah_number/head_ayah_number; -1 means no separate head word "
    "(sentence root or a clitic attached to this same word); 0 means the head is "
    "an elided element the corpus records as a placeholder. Both sentinel values "
    "carry null head verse fields."
)


class WordPartInfo(BaseModel):
    text: str
    kind: str = Field(description="prefix, stem, suffix or hidden (implied, not written)")
    irab_ar: str
    irab_en: str
    role_key: str
    role_en: str
    is_main: bool = False
    doubt: str | None = Field(default=None, description="Why this i'rab needs a teacher's check")


class WordFact(BaseModel):
    label: str
    value: str


class WordGrammarResponse(BaseModel):
    word_id: int
    surah_number: int
    ayah_number: int
    text_uthmani: str
    translation_en: str | None = None
    has_grammar: bool
    facts: list[WordFact]
    parts: list[WordPartInfo]


class NahwToken(BaseModel):
    position: int
    text_uthmani: str
    role_ar: str | None = None
    role_en: str
    role_key: str
    dep_type: str | None = None
    irab: str | None = None
    head_index: int | None = Field(default=None, description=_HEAD_INDEX_DESCRIPTION)
    head_surah_number: int | None = None
    head_ayah_number: int | None = None
    sentence_index: int | None = None
    pos_tag: str | None = None
    lemma: str | None = None
    features: str | None = None
    parts: list[WordPartInfo] = Field(default_factory=list)


class NahwVerseResponse(BaseModel):
    surah_number: int
    ayah_number: int
    tokens: list[NahwToken]
    has_annotations: bool = False
    message: str | None = None


NahwParserName = Literal["camelparser2.0", "farasa"]


class NahwParserInfo(BaseModel):
    id: NahwParserName
    label: str
    available: bool
    detail: str | None = None


class NahwParsersResponse(BaseModel):
    parsers: list[NahwParserInfo]


class NahwParseRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)
    is_quranic: bool = False
    parser: NahwParserName | None = None


class NahwParseResponse(BaseModel):
    source: str
    tokens: list[NahwToken]


class WordMorphology(BaseModel):
    text_uthmani: str
    text_imlaei: str | None = None
    root: str | None = None
    lemma: str | None = None
    pos_tag: str | None = None
    pattern: str | None = None
    tense: str | None = None
    voice: str | None = None
    gender: str | None = None
    number: str | None = None
    person: str | None = None
    features_json: dict[str, Any] | None = None


class TreebankRelation(BaseModel):
    role: str | None = None
    dep_type: str | None = None
    head_index: int | None = Field(default=None, description=_HEAD_INDEX_DESCRIPTION)
    head_surah_number: int | None = None
    head_ayah_number: int | None = None
    irab: str | None = None
    sentence_index: int | None = None


class ExplainGrounding(BaseModel):
    word_id: int
    position: int
    surah_number: int
    ayah_number: int
    verse_text: str
    translation: str | None = None
    morphology: WordMorphology
    relation: TreebankRelation | None = None
    missing_data: list[str] = []


class NahwExplainResponse(BaseModel):
    word_id: int
    language: str
    source: str
    explanation: str
    cached: bool = False
    grounding: ExplainGrounding

