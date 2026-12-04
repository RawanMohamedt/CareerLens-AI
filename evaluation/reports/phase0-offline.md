# Phase 0 offline evaluation (no model provider called)

- Dataset: v2 (46 cases, 38 CVs, 12 job texts)
- Matching code: a10d07a (unchanged by this evaluation)
- Embedding model: sentence-transformers/all-MiniLM-L6-v2 (local, offline)
- Thresholds in use: skills 0.72, review 0.55, responsibilities 0.48, acceptance 85
- Weights in use: {'skills': 45, 'responsibilities': 25, 'experience': 20, 'education': 10}

## 1. Job description lists, deterministic text reader

Micro-averaged over the jobs whose text has headings. This is the path the app uses when the text has headings, and it needs no model.

| field | precision | recall | F1 | predicted | gold | correct |
|---|---|---|---|---|---|---|
| required_skills | 0.925 | 1.0 | 0.961 | 67 | 62 | 62 |
| preferred_skills | 0.7 | 1.0 | 0.824 | 10 | 7 | 7 |
| responsibilities | 1.0 | 1.0 | 1.0 | 55 | 55 | 55 |
| experience_requirements | 0.4 | 0.364 | 0.381 | 10 | 11 | 4 |
| education_requirements | 0.4 | 0.286 | 0.333 | 5 | 7 | 2 |

Same jobs, with the leading "Experience:" / "Education:" label stripped from the reader's items, so label noise is separated from wrong content:

| field | precision | recall | F1 | predicted | gold | correct |
|---|---|---|---|---|---|---|
| required_skills | 0.925 | 1.0 | 0.961 | 67 | 62 | 62 |
| preferred_skills | 0.6 | 0.857 | 0.706 | 10 | 7 | 6 |
| responsibilities | 1.0 | 1.0 | 1.0 | 55 | 55 | 55 |
| experience_requirements | 1.0 | 0.909 | 0.952 | 10 | 11 | 10 |
| education_requirements | 1.0 | 0.714 | 0.833 | 5 | 7 | 5 |

Jobs without headings (the deterministic reader returns nothing by design; the app falls back to the model there, which is a live-phase measurement):

| field | precision | recall | F1 | predicted | gold |
|---|---|---|---|---|---|
| required_skills | 0.0 | 0.0 | 0.0 | 0 | 6 |
| preferred_skills | 0.0 | 0.0 | 0.0 | 0 | 3 |
| responsibilities | 0.0 | 0.0 | 0.0 | 0 | 0 |
| experience_requirements | 0.0 | 0.0 | 0.0 | 0 | 1 |
| education_requirements | 0.0 | 0.0 | 0.0 | 0 | 0 |

## 2. Skill matching on labeled pairs

57 pairs, labels fixed before the run. Three-way table (rows expected, columns got):

| expected | matched | review | missing |
|---|---|---|---|
| same | 16 | 5 | 4 |
| related | 0 | 2 | 18 |
| different | 0 | 0 | 12 |

Binary view (a pair labelled *same* is the positive class): precision 1.0, recall 0.64, F1 0.78 (tp 16, fp 0, fn 9, tn 32).
Three-way accuracy: 0.526.

Real matches the matcher sent to review instead of matching (uncertain, kept for a human):

- "Amazon Web Services" vs "AWS"
- "Natural Language Processing" vs "NLP"
- "Unit testing" vs "Writing unit tests"
- "Search engine optimization" vs "SEO"
- "Email marketing" vs "Email campaigns"

Real matches the matcher missed completely (false negatives):

- "Machine learning" vs "ML"
- "Large language models" vs "LLMs"
- "Google Analytics" vs "GA4"
- "CI/CD" vs "Continuous integration"

Related pairs dropped instead of kept for review:

- "Python" vs "Django"
- "HTML" vs "React"
- "SQL" vs "Database administration"
- "JavaScript" vs "TypeScript"
- "MySQL" vs "PostgreSQL"
- "TensorFlow" vs "PyTorch"
- "Docker" vs "Kubernetes"
- "Flask" vs "FastAPI"
- "Java" vs "Spring Boot"
- "Figma" vs "Adobe XD"
- "Pandas" vs "Machine learning"
- "Node.js" vs "Express"
- "AWS" vs "Azure"
- "Scikit-learn" vs "Deep Learning"
- "PHP" vs "Laravel"
- "SEO" vs "Paid advertising"
- "Prototyping" vs "Usability testing"
- "Excel" vs "Data analysis"

## 3. Responsibility matching on labeled pairs

26 pairs at the shipped threshold 0.48: precision 1.0, recall 0.615, F1 0.762 (tp 8, fp 0, fn 5, tn 13).
- expected match, got no match: "Deployed services on AWS with Docker" vs "Own services from design to production and keep them reliable"
- expected match, got no match: "Built churn models with scikit-learn and XGBoost" vs "Build and evaluate machine learning models"
- expected match, got no match: "Built a RAG chatbot with FAISS and a large language model" vs "Build retrieval pipelines with vector databases"
- expected match, got no match: "Wrote unit tests with pytest" vs "Write automated tests for backend services"
- expected match, got no match: "Presented results to management with dashboards" vs "Present findings to stakeholders"

## 4. Oracle ceiling: matcher fed perfect extractions

This is the matcher alone. The difference between these numbers and a live run is what extraction costs.

- Cases: 46
- Verdict accuracy: 26/46 = 0.565
- Macro F1: 0.56, within one step: 45/46
- False accepts (non-fit called suitable): 0 []
- False rejects (fit called not suitable): 1 ['C08-J5']
- AUC suitable vs rest: 0.877, ranking agreement: 1.0

| class | precision | recall | F1 | support |
|---|---|---|---|---|
| suitable | 0.556 | 0.833 | 0.667 | 12 |
| partial | 0.833 | 0.217 | 0.345 | 23 |
| not_suitable | 0.5 | 1.0 | 0.667 | 11 |

Confusion table (rows expected, columns predicted):

| expected | suitable | partial | not_suitable |
|---|---|---|---|
| suitable | 10 | 1 | 1 |
| partial | 8 | 5 | 10 |
| not_suitable | 0 | 0 | 11 |

Wrong verdicts: F02-J1, F08-J2, F09-J2, F11-J2, F16-J4, F18-J5, F22-J6, F28-J7en, F30-J7en, C03-J1, C05-J1, C07-J9, C08-J5, C09-J12, C10-J2, C11-J9, C12-J10, F21-J11, F22-J11, F15-J9
- carried from v1 (the same 24 cases as the 71% baseline): 15/24 = 0.625 (macro F1 0.612)
- new v2 cases: 11/22 = 0.5 (macro F1 0.51)

Cases the gold itself cannot settle (a stated rule: months within three of the line the job draws, or a degree below the one the job asks for): 13 of 46. On the other 33 cases the matcher scores 20/33 = 0.606 (macro F1 0.594).

- C05-J1: experience within 3 months of the 5-year line
- C07-J9: experience within 3 months of the 3-year line
- C09-J12: education answer is below
- C11-J9: education answer is partial
- F02-J1: experience within 3 months of the 5-year line
- F12-J3: education answer is partial
- F15-J4: education answer is partial
- F15-J9: experience within 3 months of the 3-year line; education answer is partial
- F17-J4: education answer is partial
- F17-J9: education answer is partial
- F19-J12: education answer is partial
- F21-J11: experience within 3 months of the 4-year line
- F23-J11: experience within 3 months of the 4-year line

Against the stored live baseline on the 24 v1 cases: the same verdict class in 22 of 24 (0.917). Different: F02-J1, F11-J2. The baseline ran live extractions on older code, so a difference can come from extraction, from the code, or from the model answering differently.

## 5. Skill matching at case level (oracle extractions)

Precision 0.917, recall 0.98, F1 0.947 (tp 99, fp 9, fn 2) over the frozen per-case skill labels.
- wrong match in F03-J1: requirement "REST APIs", CV skill "REST APIs"
- wrong match in F07-J2: requirement "Portfolio with end-to-end case studies", CV skill "a portfolio link or label"
- wrong match in F07-J2: requirement "Good English", CV skill "Good English"
- wrong match in F08-J2: requirement "Portfolio with end-to-end case studies", CV skill "a portfolio link or label"
- wrong match in F09-J2: requirement "Figma", CV skill "Basic Figma"
- wrong match in F11-J2: requirement "Figma", CV skill "Basic Figma"
- wrong match in F12-J3: requirement "UI and UX design for B2B enterprise products", CV skill "B2B enterprise UX"
- wrong match in F13-J3: requirement "Usability testing", CV skill "Usability testing"
- missed match in F14-J4: requirement "Data pipelines (Airflow or dbt)", CV skill "dbt"
- wrong match in F15-J4: requirement "Python", CV skill "Basic Python"
- missed match in F21-J6: requirement "SEO tools such as Search Console, Ahrefs or Semrush", CV skill "Semrush"

## 6. Education answers

Agreement with the gold answer: 0.848
- F12-J3: expected partial, got meets (status completed, degree level 1)
- F15-J4: expected partial, got meets (status completed, degree level 1)
- F17-J4: expected partial, got meets (status completed, degree level 1)
- C09-J12: expected below, got unknown (status completed, degree level 0)
- C11-J9: expected partial, got meets (status completed, degree level 1)
- F15-J9: expected partial, got meets (status completed, degree level 1)
- F17-J9: expected partial, got meets (status completed, degree level 1)

## 7. Experience answers

Agreement with the gold answer: 0.978
- C03-J1: expected unreadable, got short (years 1.0, source dates)

## 8. Date reading

48 dated entries. Exact month count: 47/48 = 0.979. On the entries whose dates are not ambiguous: 0.978 (46 entries).

Season entries (the three-month approximation):

- C02 "Summer 2022": gold 3 months, app 3
- C02 "Fall 2021": gold 3 months, app 3

Mismatches:

- C03 "2020 - unknown": gold None months, app 12
