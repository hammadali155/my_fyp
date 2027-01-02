# Guide to the grammar data

What the three grammar files contain, where they come from, and how Jawhar uses them.
Measured results are in `docs/evaluation/corpus-audit.md`. Licences are also in `NOTICE`.

## The files

**`data/corpus/quranic-corpus-morphology-0.4.txt`** — word grammar (Sarf)
- Source: Quranic Arabic Corpus, corpus.quran.com, Kais Dukes, 2011. GNU GPL.
- One line per word part: `(1:1:1:2)  somi  N  STEM|POS:N|LEM:{som|ROOT:smw|M|GEN`.
- The columns are place (surah:ayah:word:part), spelling in Buckwalter letters, type, details.

**`data/corpus/Quranic.csv`** — word grammar and sentence grammar (Sarf and Nahw)
- Source: Extended Quranic Treebank, Mendeley Data, DOI 10.17632/rk96pn66m4.1, 2025. CC BY 4.0.
- UTF-16 text with tabs, 43 columns, 139,376 rows: 128,219 written parts and 11,157 unwritten words.
- The word grammar repeats the file above. The sentence grammar was produced by a BiLSTM parser,
  then checked by its authors against i'rab books. They say it still needs full manual review.
- Its spelling lacks vowels in surahs 9-58. Jawhar always shows the Tanzil spelling instead.

**`backend/data/corpus/quran-morphology.txt`** — corrected word grammar
- Its format and content match `mustafa0x/quran-morphology` on GitHub, a corrected copy of the
  first file in Arabic letters. That page states no licence; the original is GPL.
- It writes Form I (`VF:1`) and the normal present tense (`MOOD:IND`), which the others leave blank.
- Jawhar uses it to fill in verb forms the treebank leaves out, and to cross-check moods. The app
  works without it.

## Columns of Quranic.csv that Jawhar uses

- `chapter_id`, `verse_id`, `word_id`, `tok_id`: surah, ayah, word, part. `word_id` 0 is an unwritten word.
- `sentence_id`, `token_id`: the sentence and the part's place in it. A sentence can cross ayat.
- `ref_token_id`: the part this one depends on. A part that points at itself is the root.
- `rel_label`, `rel_label_ar`: the name of that link, in English and Arabic.
- `segment`: PREFIX, STEM or SUFFIX. `pos`: the type of the part.
- `nominal_case`: NOM (رفع), ACC (نصب), GEN (جر).
- `verb_aspect`: PERF (ماضٍ), IMPF (مضارع), IMPV (أمر).
- `verb_mood`: SUBJ (نصب), JUS (جزم). Blank on a present-tense verb means رفع.
- `verb_form`: (II) to (XII). Blank on a verb or participle means Form I.
- `derived_nouns`: ACT_PCPL (اسم فاعل), PASS_PCPL (اسم مفعول), VN (مصدر).
- `verb_voice`: PASS. `person`, `gender`, `number`: 1/2/3, M/F, S/D/P.
- `nominal_state`: INDEF. `special_group`: families of إنّ, كان and كاد.

## Three things that are easy to get wrong

1. **A link name is not always a role.** In `لَمْ يَلِدْ` the particle is the head, and the verb hangs
   from it by a link called نفي. The verb is not "negation"; it is a jussive verb.
2. **There is no مبتدأ label.** A noun is the مبتدأ when a خبر hangs from it.
3. **Some tags contradict each other.** In 2:80 the Arabic label of `ٱلنَّارُ` says object, but the
   English label says subject and the noun is مرفوع, so it is the فاعل.

## How Jawhar uses them

- `app/services/word_parts.py` reads the parts, `word_parts_seed.py` stores them in `word_parts`.
- `app/services/irab.py` states the i'rab by fixed rules. It uses no AI.
- The verified spelling decides when a case tag and a role disagree, if the written ending allows
  the role. Otherwise the word is marked "needs checking" and nothing is guessed.
- `app/services/word_pattern.py` names a pattern only when the form or strong root letters fix it.
- The older `nahw_annotations` table is unchanged and keeps the source labels as they are.
- **No Arabic teacher has checked the rules yet.** The sheet for that is `docs/evaluation/irab-review.md`.
