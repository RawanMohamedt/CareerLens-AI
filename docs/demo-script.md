# Demo script (about 10 minutes)

## Before the day

1. Install and test: `pip install -r requirements-api.txt`, then `pytest`.
   Expect `297 passed, 1 skipped, 2 xfailed`. The 2 expected failures are known
   scoring findings, kept visible on purpose (see `docs/architecture.md`).
2. Put the keys in `.env` and the password in `.streamlit/secrets.toml`.
3. Run `streamlit run app.py` and do one full analysis the evening before, so
   the 90 MB embedding model is already downloaded.
4. Use the fictional files in the repo, not a real CV:
   `evaluation/datasets/v1/cvs/F01.txt`, `F02.txt`, `F03.txt` and
   `evaluation/datasets/v1/jobs/J1.txt`. A real CV goes to an outside AI
   provider and is saved in `outputs/` for 7 days.
5. Take screenshots of the three results as a backup in case the network or a
   provider is down.

## Free-tier limits: what to avoid

- Each analysis calls a provider about twice and takes 10 to 60 seconds. Free
  Groq and Gemini plans are limited per minute and per day.
- Do not run the live evaluation (`run_evaluation.py` without `--mode replay` or
  `--mode metrics`). It makes dozens of calls and will hit the limit. Show the
  saved report instead: `evaluation/reports/baseline-v0.md`.
- Do not click the analyze button twice in a row or re-run the same pair to
  "see if it changes". Wait at least a minute between analyses.
- Use at most 3 live analyses in total. Keep the rest as screenshots.
- If a provider returns a rate limit, the app waits a short time and retries,
  then shows a retry message. Say so calmly, move on to the next step and use a
  screenshot.

## Steps

| # | Show | Say |
|---|---|---|
| 1 | README top and the pipeline diagram in `docs/architecture.md` | "The system reads a CV and a job description and gives a fit score with reasons. Language models only read the text. The score itself is plain rules plus a small local similarity model, so it is explainable." |
| 2 | Open the app, log in, upload `F01.txt` and paste `J1.txt` | "A senior Python developer against a Python backend job." |
| 3 | Wait for the result. Point to the score and the four sub-scores | "Four axes: skills 45, responsibilities 25, experience 20, education 10. Expected score is about 74, 'Potentially Suitable'. It can move a few points between runs because the model output is not identical every time." |
| 4 | Open the required-skills list | "Every required skill shows why it matched or why it did not: by name, by alias, by meaning, or missing." |
| 5 | Show the learning links | "For each missing skill it points to an official documentation page from a fixed trusted list. The model cannot invent links." |
| 6 | Analyze `F03.txt` (a junior) against the same job | "Expected score is about 18, rejected, with a seniority warning. The system does not call a weak CV suitable." |
| 7 | Optional, only if time and no rate limit: `F02.txt` against `J1.txt` | "A mid-level developer. Expected about 51, 'Needs Review'." |
| 8 | Show `evaluation/reports/baseline-v0.md` | "On 24 fictional English CV and job pairs the system gave the expected verdict in 17 (71%), never more than one step away, and never called a non-fit suitable. It is stricter than our labels on near matches." |
| 9 | Show the terminal: `pytest` | "297 automated tests, no provider calls." |
| 10 | Optional: `uvicorn api:app` and open `/docs` | "The same logic is available as an HTTP API." |

## Be ready to say honestly

- The 71% is on a small fictional English set. It shows direction, not real-world accuracy.
- Arabic CVs and jobs were not part of the headline result.
- Scores were not tuned to these 24 pairs.
- Three known scoring issues are documented and left unfixed until they can be
  tested on more data (see `docs/architecture.md`).
