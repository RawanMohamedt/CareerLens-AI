# CareerLens evaluation report

- Label: baseline-v0-recheck
- Date: 2026-12-04T18:53:06
- Code version (git): a10d07a
- Evaluation dataset: v1 (24 cases, 24 scored)
- LLM: {'groq': 'openai/gpt-oss-20b', 'gemini': 'gemini-flash-latest'}
- Prompt versions: {'resume': 'resume-v1', 'job': 'job-v1'}
- Embedding model: sentence-transformers/all-MiniLM-L6-v2
- Weights: {'skills': 45, 'responsibilities': 25, 'experience': 20, 'education': 10}; thresholds: {'acceptance': 85, 'skill_match': 0.72, 'skill_review': 0.55, 'responsibility': 0.48, 'relevance_full_credit': 50.0}
- Execution time: 0.0 s total, None s per case
- Errors: 0

## Matching

- Accuracy: 17/24 = 71%
- Macro F1: 0.723
- Within one step: 24/24
- False accepts (a non-fit called suitable): 0
- False rejects (a fit called not suitable): 0
- AUC suitable vs rest: 0.972
- Ranking agreement: 1.0

Confusion table (rows expected, columns predicted)

| expected | suitable | partial | not_suitable |
|---|---|---|---|
| suitable | 5 | 1 | 0 |
| partial | 0 | 4 | 6 |
| not_suitable | 0 | 0 | 8 |

Per class

| class | precision | recall | F1 | support |
|---|---|---|---|---|
| suitable | 1.0 | 0.833 | 0.909 | 6 |
| partial | 0.8 | 0.4 | 0.533 | 10 |
| not_suitable | 0.571 | 1.0 | 0.727 | 8 |

Wrong cases: F08-J2, F09-J2, F16-J4, F18-J5, F22-J6, F28-J7en, F30-J7en

## Honest notes

- The expected verdicts were fixed before the run (not by independent reviewers) and the scoring was never tuned to them.
- The data is fictional. A small set (a few dozen pairs) shows direction, not a precise accuracy.
- Model providers do not promise identical output between runs.
