# Farasa Nahw Parser Sidecar

Free-text Nahw (syntax) parser sidecar for Jawhar. Wraps the QCRI
**ArabicRBGParser** Java CLI (`RBGParserWrapper.jar`, which itself uses Farasa
segmentation + POS tagging + a pretrained RBGParser dependency model) behind
the **same `GET /health` + `POST /parse` contract** as the CamelParser sidecar
in `services/nahw_parser/`. The Jawhar backend selects it with
`"parser": "farasa"` on `POST /api/v1/nahw/parse`, or `NAHW_DEFAULT_PARSER=farasa`,
via `NAHW_FARASA_PARSER_URL` (default `http://localhost:8766`).

**Corpus-first is unaffected:** verified Quranic/corpus text returns
`source: "corpus"` and never calls this sidecar. This parser is **machine-parsed
output, never corpus gold**; callers must label it machine-parsed.

## Research-purpose-only license (read first)

ArabicRBGParser / Farasa are released by QCRI **for research purpose only**.
Verbatim upstream notice:

    QCRI FARASA package for processing Arabic text is being made
    public for research purpose only.
    For non-research use, please contact:

        Kareem M. Darwish <kdarwish@hbku.edu.qa>
        Hamdy Mubarak <hmubarak@hbku.edu.qa>
        Ahmed Abdelali <aabdelali@hbku.edu.qa>

    This library is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.

**Non-research use requires contacting QCRI** (see contacts above; project
contacts also list Mohamed Eldesouki <mohamoha@hbku.edu.qa>). The ArabicRBGParser
wrapper code itself is MIT-licensed (MIT RBGParser), but the Farasa jars, model,
and trained parser inherit the QCRI research-only constraint.

## Required manual artifacts (NOT vendored into git)

Nothing Farasa-related is committed to this repository. You must obtain these
yourself; several may require free registration on https://farasa.qcri.org
(no anonymous public mirror), and `RBGParserWrapper.jar` must be built/downloaded
as documented upstream:

1. **`RBGParserWrapper.jar`** — build/download per
   https://github.com/qcri/ArabicRBGParser (`new_label` branch; runs
   `java -jar "RBGParserWrapper.jar" -i <inputFile> -o <outputFile>`;
   requires **exactly 4 arguments**). Place at `dist/RBGParserWrapper.jar`
   or point `FARASA_JAR_PATH` at it.
2. **Farasa segmenter jar** — download `FarasaSegmenterJar.jar` into `dist/lib/`.
3. **Farasa POS tagger jar** — download `FarasaPOSJar.jar` (a.k.a.
   `FarasaPOSTaggerJar.jar`; see upstream) into `dist/lib/`. Farasa:
   https://github.com/qcri/Farasa, http://farasa.qcri.org.
4. **Pretrained dependency model** — download `arabic.model.farasa.107`
   (http://alt.qcri.org/resources/arabic_parser/arabic.model.farasa.107)
   into `src/data/`. Upstream reads `data/arabic.model.farasa.107`, resolved
   relative to the **working directory**, plus `unimap/arabic.uni.map`; set
   `FARASA_WORK_DIR` (or run from the ArabicRBGParser install) accordingly.
   **Verify exact paths against your upstream build.**
5. **Java 8+ runtime** (`JAVA_BIN`; any recent LTS JRE; upstream tested on
   Java 8/11). Consider `JAVA_TOOL_OPTIONS=-Xmx2g`; the RBG model is heavy.
   (The subprocess invocation itself is exactly
   `java -jar <jar> -i <in> -o <out>`.)

Nothing here is downloaded automatically; no jars or model files are committed.

## Setup

```bash
cd services/farasa_nahw_parser
./setup.sh
```

Creates `.venv`, installs FastAPI/uvicorn/pydantic + test deps from
`requirements.txt` (uv preferred, `python3 -m venv` + pip fallback), and prints
the manual download checklist. FastAPI/Java are **not** loaded at import time.

## Run

```bash
cd services/farasa_nahw_parser
.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8766
# or: .venv/bin/python app.py
```

## Environment variables

| Var | Default | Meaning |
|-----|---------|---------|
| `FARASA_JAR_PATH` | `dist/RBGParserWrapper.jar` next to `app.py` | path to `RBGParserWrapper.jar` |
| `JAVA_BIN` | `java` | Java executable name or path |
| `FARASA_TIMEOUT_SECONDS` | `60` | per-request subprocess timeout (seconds); timeout → 502 |
| `FARASA_WORK_DIR` | inherit | working directory for the Java subprocess (model + unimap resolution) |

## Contract (identical to CamelParser sidecar)

### `GET /health`

```bash
curl http://127.0.0.1:8766/health
```

```json
{"status":"ok","parser":"farasa","loaded":true,"error":null}
```

`loaded` is `false` + `error` set when `RBGParserWrapper.jar` is missing or no
Java binary is found; **`/health` never crashes**. `status` stays `"ok"` for the
service itself.

### `POST /parse`

```bash
curl -X POST http://127.0.0.1:8766/parse \
  -H 'Content-Type: application/json' \
  -d '{"text":"الطلاب يدرسون النحو"}'
```

```json
{"parser":"farasa","tokens":[
  {"surface_form":"الطلاب","lemma":"طالب","pos":"N","dep_label":"SBJ","head":2,"features":"det=n|gen=m|num=p","sentence_index":0},
  {"surface_form":"يدرسون","lemma":"درس","pos":"V","dep_label":"ROOT","head":0,"features":"det=n|gen=m|num=p","sentence_index":0}
]}
```

(Token values above are **illustrative**; actual output depends on the Farasa
artifacts. `features` is `null` when `_`.)

- `text` required, non-empty, **max 500 chars** (`MAX_TEXT_CHARS`), else **422**.
- **502** on any `ParserError`: Java failure / nonzero exit / timeout /
  missing output file / empty output / **malformed CoNLL-X row**; **never an
  empty 200 and never a partial/corrupt token list**. (The backend maps this to
  502; sidecar unreachable → backend 503.)
- Runs `subprocess.run([java, "-jar", jar, "-i", in, "-o", out], timeout=...)`
  inside a lock; temp input/output files are cleaned up.
- Input file: Arabic text, **one sentence per line** (upstream processes each
  non-empty line independently; blank lines produce blank output). `text`
  (≤500 chars) is passed through unchanged apart from `strip()`.

## Output normalization (`_tokens_from_conllx`, pure + unit-tested)

Contract keys per token: `surface_form, lemma, pos, dep_label, head, features, sentence_index`.

- **Blank lines** are sentence boundaries; `sentence_index` starts at 0;
  `#` comment lines are skipped; any non-blank line that is not a valid token
  row raises `ParserError` (no partial list).
- **Classic CoNLL-X** (≥8 fields, tab- or space-separated): `FORM=row[1]`,
  `LEMMA=row[2]`, `CPOSTAG=row[3]`, `POSTAG=row[4]`, `FEATS=row[5]`,
  `HEAD=row[6]`, `DEPREL=row[7]`; extra `PHEAD/PDEPREL` ignored.
- **ArabicRBGParser `classifySentences` variant** (10 fields, per upstream
  `DependencyParser.classifySentences` + `Conll06Reader` source): FEATS is
  **split into three fields** `row[5..7]` (`det=X`,`gen=Y`,`num=Z`),
  `HEAD=row[8]`, `DEPREL=row[9]`, **no trailing padding**. Layout is
  auto-detected; classic layout wins when `HEAD=row[6]`.
- `pos` = `POSTAG`, falling back to `CPOSTAG`, then `_`. (Upstream itself
  backfills `_`↔CPOSTAG.)
- `head` = integer `HEAD` (`0` = sentence root); non-integer `HEAD`, non-integer
  token `ID`, empty `FORM`, empty `DEPREL`, or short rows → `ParserError`.
- **`dep_label` = raw `DEPREL`, verbatim** (not remapped here; unknown labels
  are handled downstream by `backend/app/services/nahw_mapping.py`
  →`other`, logged once, never crashing).
- `features` = `FEATS` verbatim (classic), or `|`.join of the three FEATS
  fields (RBG variant); `_`/empty→`null`.
- `lemma` = `LEMMA`, `_`/empty→`null`. `surface_form` required non-empty.

## Real-output fixture status (honest)

**No real `RBGParserWrapper.jar` output was captured in this environment.**
Real Farasa/QCRI artifacts are not installed here (no `RBGParserWrapper.jar`,
no `FarasaSegmenterJar.jar`/`FarasaPOSJar.jar`, no `arabic.model.farasa.107`;
building upstream requires NetBeans/ant; QCRI downloads need registration), and
**nothing is vendored into git**. The normalizer is implemented per (a) the
CoNLL-X standard, (b) the task's documented mapping, and (c) **upstream
ArabicRBGParser `new_label` source** (`RBGParserWrapper.conll06_format`,
`DependencyParser.classifySentences`, `Conll06Reader`), which shows the
10-field variant above. **Fixture-based tests use clearly-labelled SYNTHETIC
samples, not captured output.** Once artifacts are installed, capture a real
fixture and verify before production:

```bash
cd services/farasa_nahw_parser
printf 'الطلاب يدرسون النحو\n' > /tmp/farasa_in.txt
java -jar dist/RBGParserWrapper.jar -i /tmp/farasa_in.txt -o /tmp/farasa_out.txt
cat /tmp/farasa_out.txt   # confirm 8- vs 10-field layout; adjust if it differs
```

`test_real_parser_smoke` runs only when `FARASA_JAR_PATH` points at an installed
jar (+ `JAVA_BIN`); otherwise it **skips with a clear reason**. A skipped test
is **not** a claim that Farasa works end-to-end; no real-jar integration is
claimed here. Subprocess wiring (argv, `-i`/`-o`, nonzero exit, missing output,
timeout, malformed output → `ParserError`) is tested with a **fake `java`
script**, not a real Farasa run. See `test_smoke.py`.
