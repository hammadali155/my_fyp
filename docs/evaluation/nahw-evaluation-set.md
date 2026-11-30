# Nahw evaluation set

Source of truth: the local read-only Quran corpus at `backend/jawhar.db`. Gold roles, dependency labels, heads and i'rab are the EQTB-derived `nahw_annotations` rows joined to `words` by `word_id`; references come from `verses` + `surahs`. No sample text, reference or annotation is hand-written.

## Sampling unit and fixed sample

The sampling unit is a **verse**, not a word. One sidecar `/parse` call is made per sampled verse, so the parser sees whole-verse context and every gold token of that verse can be scored.

Eligible verse pool (`scripts/evaluate_nahw.py::dry_run`):

- `verses.text_imlaei` is present and non-empty;
- `LENGTH(text_imlaei) <= 500` (the sidecar's `/parse` body limit), and `<= --max-chars` when that optional cap is supplied (default 500);
- at least one `nahw_annotations` row exists for the verse;
- split filter: `--split all` (default) keeps all surahs, `--split test` keeps even-numbered surahs;
- `--heldout-surahs LOW-HIGH` overrides `--split` and keeps only that inclusive surah range.

The pool is sorted by `(surah.number, ayah_number)`, then `random.Random(seed).sample(pool, sample)` selects the fixed sample; the result is sorted again by reference before parsing. The baseline command uses **seed 42** and **1000 verses**. `--sample 0` (or a sample larger than the pool) selects the whole pool. Changing seed, sample, split or held-out range defines a different run and a different report file.

Gold tokens are selected by `words.position` order and carry: word text (`text_uthmani`), gold Arabic role (`nahw_annotations.role`), gold `dep_type`, head as `(head_surah_number, head_ayah_number, head_index)` and `irab`.

## Exclusions

- Verses without stored Imlaei text, without annotations, or longer than 500 characters are never sampled and are never sent to a parser.
- A parser token is aligned to a gold token **only by 1-based position**. Token-count differences (common when a parser splits clitics differently from the corpus) are not silently scoreable: each unmatched gold position gets `predicted token missing`, and each unmatched parser position gets `no gold token at position`; both are written to the disagreement CSV.
- No gold text or reference is rewritten to make a parse look better. Surface differences are reported as `surface` but are not part of the role/head accuracy numbers.

## Dry-run validation

`--dry-run` performs no network calls. It re-opens the corpus read-only and rejects the run if any sampled verse has:

- a duplicate `surah:ayah` reference;
- no gold annotations, word positions not contiguous from 1, or an annotation `token_index` different from its word's `position`;
- an empty word text, role or `dep_type`;
- a positive `head_index` whose `head_surah_number:head_ayah_number` does not resolve in `verses`, or whose head reference is missing;
- a sentinel head (`-1` = no separate head word, `0` = elided head) carrying a surah/ayah.

Only a clean dry-run is allowed to proceed to sidecar calls.

## Scoring

- **role_key agreement:** gold role through `nahw_service.role_info` vs parser `dep_label` through `nahw_mapping.dep_label_to_role` (e.g. `Subj` and `SBJ` both map to `subject`, while gold `Poss` and parser `IDF` both map to `mudaf_ilayhi`).
- **raw dep_label agreement:** `normalize_dep_label(gold dep_type) == normalize_dep_label(parser dep_label)`. Reported separately because canonical agreement can hold while raw labels differ.
- **head agreement:** full `(head_surah_number, head_ayah_number, head_index)` comparison; `-1` and `0` are exact sentinels and are never treated as positions adjacent to 1. When a side has no reference context, only the index is compared.
- **irab agreement:** only when the parser actually emits `irab`. The current sidecars emit none, so this is reported as `not measured` rather than as zero accuracy.
- **skipped / mismatched token counts:** aligned token total, skipped gold tokens, extra parser tokens, surface mismatches and the number of disagreement rows are printed on every run.

## Held-out policy and limitations

`--heldout-surahs LOW-HIGH` samples every eligible verse in the range (ignoring `--sample`/`--split`) so a held-out number cannot be inflated by subsampling easy verses. Nothing in this harness is trained on our corpus: the sidecar is called directly via `/parse`, and `/api/v1/nahw/parse` is deliberately never used because it returns corpus gold for Quranic text. CamelParser2.0 was trained by CAMeL-Lab on its own data, so even a held-out surah range is not a claim that our verses were absent from the parser's training data. Farasa/ArabicRBGParser is research-only; its QCRI jars/models are not vendored here, so its real artifacts must be installed manually before a Farasa run is possible.

## Reproduce

```bash
cd backend
uv run python ../scripts/evaluate_nahw.py --dry-run --sample 1000 --seed 42 \
  --db /home/madi/my_fyp/backend/jawhar.db
uv run python ../scripts/evaluate_nahw.py --parser camelparser2.0 --sample 1000 --seed 42 \
  --db /home/madi/my_fyp/backend/jawhar.db
```

Results and their exact commands live in `docs/evaluation/nahw-baseline.md` and `docs/evaluation/nahw-runs/`.
