# Likely questions and plain answers

**What problem does it solve?**
A recruiter or a student wants to know how well a CV fits a job and what is
missing. CareerLens gives a score with a reason for each skill and points to
official material for each gap.

**Where is AI used, and where is it not?**
Language models (Gemini and Groq) read the CV and the job and turn them into
structured data. A small local model (all-MiniLM-L6-v2) measures how similar two
texts are. The score, the weights, the status and the learning roadmap are
ordinary rules, so the same extracted data always gives the same score.

**Why not let the language model give the score directly?**
It would be harder to explain, less repeatable and impossible to test. With
rules, every point can be traced to a skill, a job line or a year of experience.

**How is the score built?**
Skills 45, responsibilities 25, experience 20, education 10. Experience and
education count in proportion to how relevant the CV is, so a CV from another
field cannot collect points without matching anything. A seniority gap blocks
acceptance. A worked example is in the README.

**How did you evaluate it?**
24 fictional English CV and job pairs with a verdict written before the run
(suitable, partial, not suitable). Result: 17 of 24 correct (71%), macro F1
0.72, never more than one step off, no non-fit called suitable. Details and the
confusion table are in `evaluation/reports/baseline-v0.md`.

**Is 71% good?**
It is a baseline, not a claim of accuracy. The errors are one-directional: the
system is too strict on "partial" fits (6 of 10 were called not suitable). That
is the safer direction for a screening tool, but it should be improved.

**What are the weaknesses of the evaluation?**
Small set (24 pairs), fictional data, labels not made by independent reviewers,
English only, a single run. The model output also varies slightly between runs.
So the numbers show direction, not precise accuracy.

**Why did you not change the scoring to get a better percentage?**
That would tune the system to the test set and make the result meaningless. Any
change must be tested on pairs that were not used for tuning.

**Which embedding model did you choose and why?**
all-MiniLM-L6-v2: small (90 MB), fast on a laptop CPU, free. We compared five
others on 57 skill pairs and 26 responsibility pairs
(`evaluation/reports/embedding_comparison.md`). None was clearly better on both
tasks, and the larger ones were slower, so we kept it.

**What about privacy?**
The CV text is sent to the outside providers for extraction. The app saves each
analysis in `outputs/` and deletes files older than 7 days. Logs hide emails,
phone numbers and keys. No real CV is in the repository. Do not use a real
person's CV in a public demo.

**What if the AI provider is down or rate limited?**
CV extraction tries Gemini then Groq. Job analysis tries Groq then Gemini. If
both fail on the CV the user sees a clear error and no fake result. If both fail
on the job text, the lists read from the text headings are used.

**How do you handle a CV that tries to give the model instructions?**
Instruction-like text is flagged, wrapped as data, and the model output is
validated against a schema. The score does not depend on model opinions.

**Why are the learning links reliable?**
They come from a fixed list of official documentation sites. The model can
suggest a topic but not a link. Anything outside the list becomes a plain search
link.

**What are the known limits?**
Free provider limits (10 to 60 seconds per analysis); output varies by a few
points between runs; the scoring has three known issues documented in
`docs/architecture.md` (a requirement containing a CV skill word can count as
matched, a degree in progress counts as earned, a job's end month is not
counted); the web app uses one shared password and is meant for a demo.

**What would you do next?**
Build a larger labeled set with independent reviewers, test the three known
issues on held-out data, evaluate Arabic separately, and test whether lower
thresholds help the "partial" cases without raising false accepts.

**Who wrote the labels and the code?**
Answer in your own words, and be specific about what you built, what you used
(libraries, hosted models) and what was generated or assisted. Do not claim
more than is true.
