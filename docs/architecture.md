# Architecture and deployment review

## Pipeline

```mermaid
flowchart TD
    A[CV upload + job description] --> B[Document extraction<br/>PDF / DOCX / TXT, content check]
    B --> C[Text cleaning and section split]
    C --> D[CV information extraction<br/>LLM, schema check, one repair, provider fallback]
    A --> E[Job description analysis<br/>headings first, LLM for title and field]
    D --> F[Skill and responsibility matching<br/>rules + MiniLM embeddings]
    E --> F
    F --> G[Experience and education matching]
    G --> H[Final matching score<br/>4 weighted axes + relevance gate]
    H --> I[Skill gap analysis<br/>Critical / High / Medium / Optional]
    I --> J[Learning roadmap<br/>official links only]
    J --> K[Final results: web app or API]
```

CV extraction and job analysis run in parallel. Scoring, gap priorities and the
roadmap are deterministic: the same extracted data gives the same result.

## Where the models are used

| Step | Model | Notes |
|---|---|---|
| CV extraction | Gemini `gemini-flash-latest` first, then Groq `openai/gpt-oss-20b` |
| Job analysis | Groq `openai/gpt-oss-20b` first, then Gemini `gemini-flash-latest` | Overridable with `GROQ_MODEL`, `GEMINI_MODEL`. Output is schema-checked. |
| Skill and responsibility similarity | `sentence-transformers/all-MiniLM-L6-v2` | Local, about 90 MB. Compared with 5 alternatives in `evaluation/reports/embedding_comparison.md`; none was clearly better. |
| Learning advisor wording | same LLM, optional | Falls back to built-in sentences. Links never come from the model. |

## Deployment review

| Area | Status | Notes |
|---|---|---|
| Streamlit | OK for a demo | One shared password, state in the browser session, not for many users at once. |
| FastAPI | OK | `uvicorn api:app`. With `APP_ENV=production` the `API_KEY` is mandatory (503 if unset). 30 calls per minute per client (429). |
| Environment variables | Documented | `.env.example` lists every setting. No key is in the code. |
| API keys | Env only | `.env` and `.streamlit/secrets.toml` are git-ignored. |
| Error handling | OK | Stable error codes; provider raw errors are not returned to clients. |
| File cleanup | OK | Temp upload files are deleted after use; web app `outputs/` files older than `OUTPUT_RETENTION_DAYS` (7) are removed at start. |
| Health check | Basic | `GET /health` returns `status` and which provider keys are set. It does not call a provider, so a quota problem will not show there. |
| Provider fallback | OK | CV: Gemini then Groq; jobs: Groq then Gemini. If both fail on the CV the user gets a clear error. If both fail on the job text, the lists read from the text headings are used and no model fields are filled. |
| Model download | Watch | First analysis downloads about 90 MB. Run one analysis before a demo. If the download fails, matching falls back to word overlap and scores are not comparable. |
| Performance | Limited by providers | One analysis is about 10 to 60 seconds, almost all of it provider latency. Embedding matching is under a second per case on CPU. |

## Known gaps (not fixed because they need evidence first)

- A requirement that contains a CV skill word can count as matched ("SQL Server Administration" by "SQL").
- A degree still in progress counts as earned.
- The end month of a job is not counted in experience years.

These change scores, so they wait for the offline replay on the evaluation set.
