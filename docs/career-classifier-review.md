# Career classifier review

## What exists

1. **A trained model** (TF-IDF + Logistic Regression, 23 classes). It was removed in
   commit 3356bd8. The only record left is its metadata: accuracy 0.593, macro F1
   0.567, created 2026-11-06.
2. **`career_classifier.py`**, an LLM classifier (Gemini, then Groq). The web app and
   the API do not call it. The specialty shown to the user comes from the CV
   extraction (`suggested_specialty`). Only `scripts/check_career_classifier.py`
   uses it.

## What could be checked

| Question | Answer |
|---|---|
| Data quality | Cannot be checked. The training notebook in git history is an empty file (0 bytes) and the dataset was never committed. |
| Data leakage | Cannot be ruled out. No split code, no duplicate check. Public resume datasets often contain many near-identical resumes; if the same resume is in train and test, accuracy looks better than it is. |
| Baseline | None recorded. 59% on 23 classes means little without the share of the biggest class and a simple keyword baseline. |
| Per-class results | Not recorded, so weak classes are unknown. |
| Reproducible | No. Not the data, the split, the seed or the code. |

## Conclusion

- **Do not bring the trained model back.** Its result cannot be reproduced or
  trusted, 59% is low for a feature the user would see, and it was never used.
- **Keep `career_classifier.py` only as an optional experiment**, clearly not part of
  the product. It has no measured accuracy. Its output is a suggestion from an LLM,
  and it says so (confidence is High, Medium or Low, not a probability).
- **If a classifier is wanted later**, the minimum is: a dataset with its source
  and license, de-duplication before the split, a stratified held-out set, a
  majority-class and a keyword baseline, per-class F1, and a result file under
  `evaluation/reports/`. The `field` column in `evaluation/datasets/v1/cases.csv`
  can serve as a first small check of the LLM classifier (a few CVs, so it shows
  direction only).

No code or scoring was changed by this review.
