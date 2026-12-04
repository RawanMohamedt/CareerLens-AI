# Embedding model comparison

Dataset: datasets/v1 (57 skill pairs, 26 responsibility pairs, labels fixed in advance).
Positive = the CV text really covers the job text. The app uses 0.72 for skills and 0.48 for responsibilities.

| model | skills F1 at 0.72 (P/R) | skills best F1 (thr) | skills AUC | resp. F1 at 0.48 (P/R) | resp. best F1 (thr) | resp. AUC | s per 100 pairs | size MB |
|---|---|---|---|---|---|---|---|---|
| sentence-transformers/all-MiniLM-L6-v2 | 0.632 (0.923/0.48) | 0.773 (0.55) | 0.861 | 0.762 (1.0/0.615) | 0.923 (0.22) | 0.976 | 0.48 | 91 |
| sentence-transformers/all-MiniLM-L12-v2 | 0.667 (0.929/0.52) | 0.766 (0.55) | 0.874 | 0.762 (1.0/0.615) | 0.96 (0.2) | 0.988 | 0.97 | 133 |
| sentence-transformers/paraphrase-MiniLM-L6-v2 | 0.611 (1.0/0.44) | 0.72 (0.36) | 0.833 | 0.818 (1.0/0.692) | 0.897 (0.2) | 0.959 | 0.46 | 91 |
| BAAI/bge-small-en-v1.5 | 0.712 (0.618/0.84) | 0.784 (0.75) | 0.853 | 0.667 (0.5/1.0) | 0.96 (0.63) | 0.964 | 0.87 | 133 |
| intfloat/e5-small-v2 | 0.61 (0.439/1.0) | 0.714 (0.85) | 0.792 | 0.667 (0.5/1.0) | 0.917 (0.83) | 0.964 | 1.08 | 133 |
| sentence-transformers/all-mpnet-base-v2 | 0.732 (0.938/0.6) | 0.773 (0.68) | 0.856 | 0.762 (1.0/0.615) | 0.923 (0.21) | 0.97 | 2.93 | 438 |
