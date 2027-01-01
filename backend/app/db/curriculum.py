"""Authored grammar concepts for the learning curriculum.

``reviewed_by`` names whoever approved a concept; without it the concept is a
draft, hidden from learners unless ``CURRICULUM_SHOW_DRAFTS`` is on. The current
approval is provisional, by the project team. Replace it with the teacher's name
once a qualified Arabic teacher has checked the rule.
Quranic words are never typed here. Worked examples point at corpus positions,
and seeding fails if the corpus tag there differs from ``expect``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

PROVISIONAL_REVIEWER = "Hammad Ali (project team, provisional)"


@dataclass(frozen=True)
class WorkedRef:
    surah: int
    ayah: int
    position: int
    expect: dict[str, str]
    note: str


@dataclass(frozen=True)
class ConceptSpec:
    slug: str
    title: str
    title_ar: str
    strand: str
    summary: str
    rule: list[tuple[str, str]]
    prompt: str
    explanation: str
    worked: list[WorkedRef]
    requires: tuple[str, ...] = ()
    labels: dict[str, str] = field(default_factory=dict)
    reviewed_by: str | None = None


CONCEPTS: tuple[ConceptSpec, ...] = (
    ConceptSpec(
        slug="word-types",
        reviewed_by=PROVISIONAL_REVIEWER,
        title="The three kinds of word",
        title_ar="أقسام الكلمة",
        strand="nahw",
        summary="Every Arabic word is a noun, a verb or a particle.",
        rule=[
            ("Noun (اسم)", "Names a person, thing, quality or idea. It is not tied to a time. Adjectives count as nouns in Arabic grammar."),
            ("Verb (فعل)", "Describes an action or state tied to a time: past, present or a command."),
            ("Particle (حرف)", "Has no full meaning alone. It connects or changes other words, like 'in', 'from' or 'not'."),
            ("A quick test", "If a word starts with ال or ends with tanwin, it is a noun."),
        ],
        prompt="What kind of word is highlighted?",
        explanation="{word} is a {answer}.",
        labels={"ism": "Noun (اسم)", "fil": "Verb (فعل)", "harf": "Particle (حرف)"},
        worked=[
            WorkedRef(112, 2, 2, {"pos_tag": "N"}, "It starts with ال, so it is a noun."),
            WorkedRef(112, 3, 2, {"pos_tag": "V"}, "It describes an action, so it is a verb."),
            WorkedRef(112, 3, 1, {"pos_tag": "NEG"}, "It means 'not' and needs a verb after it, so it is a particle."),
        ],
    ),
    ConceptSpec(
        slug="verb-tenses",
        reviewed_by=PROVISIONAL_REVIEWER,
        title="Past, present and command",
        title_ar="الماضي والمضارع والأمر",
        strand="sarf",
        summary="An Arabic verb has one of three shapes.",
        rule=[
            ("Past (ماضٍ)", "The action is complete. The doer is shown by an ending added after the verb."),
            ("Present (مضارع)", "The action is happening or will happen. The verb starts with one of four letters: أ ن ي ت."),
            ("Command (أمر)", "Tells someone to do something."),
        ],
        prompt="Which form is the highlighted verb?",
        explanation="{word} is {answer}.",
        labels={"past": "Past (ماضٍ)", "present": "Present (مضارع)", "command": "Command (أمر)"},
        worked=[
            WorkedRef(110, 1, 2, {"tense": "PERF"}, "A completed action: past."),
            WorkedRef(110, 2, 3, {"tense": "IMPF"}, "It starts with ي: present."),
            WorkedRef(112, 1, 1, {"tense": "IMPV"}, "It tells the listener to do something: a command."),
        ],
        requires=("word-types",),
    ),
    ConceptSpec(
        slug="case-endings",
        reviewed_by=PROVISIONAL_REVIEWER,
        title="The three cases of a noun",
        title_ar="الرفع والنصب والجر",
        strand="nahw",
        summary="The end of a noun shows its job in the sentence.",
        rule=[
            ("Raf' (رفع)", "The basic sign is damma. The doer of a verb, for example, takes raf'."),
            ("Nasb (نصب)", "The basic sign is fatha. The object of a verb, for example, takes nasb."),
            ("Jarr (جر)", "The basic sign is kasra. A noun after a preposition, for example, takes jarr."),
            ("Later", "Some nouns, such as duals and sound plurals, use other signs. They come in a later lesson."),
        ],
        prompt="Which case is the highlighted noun in?",
        explanation="{word} is {answer}.",
        labels={"raf": "Raf' (مرفوع)", "nasb": "Nasb (منصوب)", "jarr": "Jarr (مجرور)"},
        worked=[
            WorkedRef(112, 2, 1, {"irab": "مرفوع"}, "It ends with damma: raf'."),
            WorkedRef(1, 6, 2, {"irab": "منصوب"}, "It ends with fatha: nasb."),
            WorkedRef(110, 2, 5, {"irab": "مجرور"}, "It follows a preposition and ends with kasra: jarr."),
        ],
        requires=("word-types",),
    ),
    ConceptSpec(
        slug="nominal-sentence",
        reviewed_by=PROVISIONAL_REVIEWER,
        title="The nominal sentence",
        title_ar="المبتدأ والخبر",
        strand="nahw",
        summary="A sentence can start with a noun and needs no word for 'is'.",
        rule=[
            ("Mubtada (مبتدأ)", "The noun or pronoun the sentence is about."),
            ("Khabar (خبر)", "What is said about the mubtada. It completes the meaning."),
            ("Case", "Both the mubtada and a single-word khabar are in raf'."),
        ],
        prompt="Which word is the khabar of {context}?",
        explanation="{word} is the khabar: it completes the meaning of {context}.",
        worked=[
            WorkedRef(112, 2, 1, {"irab": "مرفوع"}, "The mubtada: the sentence is about this word."),
            WorkedRef(112, 2, 2, {"role": "خبر", "irab": "مرفوع"}, "The khabar: what is said about the mubtada."),
        ],
        requires=("case-endings",),
    ),
    ConceptSpec(
        slug="lam-jussive",
        reviewed_by=PROVISIONAL_REVIEWER,
        title="Negating with lam",
        title_ar="لم والفعل المضارع المجزوم",
        strand="nahw",
        summary="Lam makes a present verb jussive and gives it a negative past meaning.",
        rule=[
            ("What it does", "The particle lam comes before a present-tense verb and means 'did not'."),
            ("The verb changes", "The verb becomes majzum (مجزوم). The basic sign is sukun on its last letter."),
            ("Meaning", "The verb keeps its present shape, but the meaning is past."),
        ],
        prompt="Which word is made majzum by {context}?",
        explanation="{word} is a present-tense verb made majzum by {context}.",
        worked=[
            WorkedRef(112, 3, 1, {"pos_tag": "NEG"}, "The particle lam."),
            WorkedRef(112, 3, 2, {"tense": "IMPF", "irab": "مجزوم"}, "A present-tense verb after lam, so it is majzum."),
        ],
        requires=("verb-tenses",),
    ),
    ConceptSpec(
        slug="kana",
        reviewed_by=PROVISIONAL_REVIEWER,
        title="Kana and its sentence",
        title_ar="كان واسمها وخبرها",
        strand="nahw",
        summary="Kana enters a nominal sentence and changes the case of the khabar.",
        rule=[
            ("What it does", "Kana comes before a nominal sentence. It often means 'was'."),
            ("Ism of kana (اسم كان)", "The old mubtada. It stays in raf'."),
            ("Khabar of kana (خبر كان)", "The old khabar. It changes to nasb."),
            ("Word order", "The khabar may come before the ism."),
        ],
        prompt="Which word is the khabar of {context}?",
        explanation="{word} is the khabar of {context}, so it is in nasb.",
        worked=[
            WorkedRef(112, 4, 2, {"tense": "IMPF", "irab": "مجزوم"}, "The verb kana in the present, majzum after lam."),
            WorkedRef(112, 4, 4, {"role": "خبر يكن", "irab": "منصوب"}, "The khabar of kana, in nasb. Here it comes first."),
            WorkedRef(112, 4, 5, {"role": "اسم يكن", "irab": "مرفوع"}, "The ism of kana, in raf'."),
        ],
        requires=("nominal-sentence", "lam-jussive"),
    ),
)

SURAH_GOALS: dict[int, tuple[str, ...]] = {
    112: tuple(concept.slug for concept in CONCEPTS),
}
