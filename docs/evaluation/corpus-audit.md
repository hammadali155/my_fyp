# Corpus audit

Written by `scripts/audit_corpus.py`; do not edit by hand.

This finds tags that contradict each other. A tag that is wrong but consistent is not
found here, so this is not an accuracy figure.

- Words: 77,429. Every word is rebuilt exactly from its parts.
- Written parts: 128,219. Unwritten words: 11,157, of which 6,674 are hidden pronouns.
- Words with more than one grammatical role: 27,121.
- Present-tense verbs: 8,330. Both morphology sources give the same mood for 8,328.
- Verb forms filled in from the corrected copy: 34.
- Parts given an i'rab: 134,893. Marked "needs checking": 656 (0.5%).

## Why parts are marked

- 274: The source does not give this word a clear role.
- 252: The source gives this word a case but no clear role.
- 55: The source calls this «…» but marks it with another case which does not fit.
- 51: The verb is passive but the source calls this its doer.
- 22: The two role labels in the source disagree.
- 2: The source calls this «…»» but marks it with another case which does not fit.

The full list is in `irab-doubts.csv`.
