# CareerLens API / واجهة CareerLens البرمجية

English first, Arabic below each section. / الإنجليزي أولاً والعربي تحت كل قسم.

## 1. Run it / التشغيل

```bash
pip install -r requirements-api.txt
export GROQ_API_KEY=...        # job analysis and CV extraction
export GEMINI_API_KEY=...      # fallback provider
export API_KEY=choose-a-secret # optional, see below
uvicorn api:app --host 0.0.0.0 --port 8000
```

| Variable | Default | Meaning |
|---|---|---|
| `GROQ_API_KEY`, `GEMINI_API_KEY` | none | Provider keys. Never put them in code. `/health` shows whether each one is set. |
| `API_KEY` | not set | When set, `/v1/analyze` requires the header `X-API-Key: <value>`. Set it in any shared environment. |
| `APP_ENV` | not set | Set to `production` to make `API_KEY` mandatory. Without a key the service then answers 503 `api_key_not_configured` instead of running open. |
| `API_RATE_LIMIT_PER_MINUTE` | 30 | Calls per minute for each API key (or each client address when there is no key). Returns 429 `rate_limited` above it. `0` turns it off. |
| `API_MAX_PDF_PAGES` | 15 | Longest accepted PDF. Returns 413 `too_many_pages`. |
| `API_MAX_TEXT_CHARS` | 60000 | Text sent to the models is cut at this length, so one huge file cannot use up the provider quota. |
| `API_TIMEOUT_SECONDS` | 120 | Longest time one analysis may take. Returns 504 after that. |
| `API_MAX_UPLOAD_MB` | 10 | Largest accepted file. Returns 413 above it. |
| `API_WORKERS` | 2 | Analyses that run at the same time. |

الاستخدام: ثبّتي المتطلبات، ضعي مفاتيح الـ API في متغيرات البيئة (مش في الكود)، وشغّلي `uvicorn`. لو حطيتي `API_KEY` لازم كل طلب على `/v1/analyze` يبعت الهيدر `X-API-Key`.

## 2. Endpoints / نقاط الاتصال

### `GET /health`

Returns `200` with `{"status": "ok", "providers_configured": {"groq": true, "gemini": true}}`. No key needed. Use it for load balancer checks.

### `POST /v1/analyze`

`multipart/form-data`:

| Field | Type | Required | Notes |
|---|---|---|---|
| `cv_file` | file | yes | `.pdf`, `.docx` or `.txt` |
| `job_text` | text | one of the two | Job description as plain text |
| `job_file` | file | one of the two | Job description as `.pdf`, `.docx` or `.txt`. If both are sent, the file is used. |

```bash
curl -X POST http://localhost:8000/v1/analyze \
  -H "X-API-Key: $API_KEY" \
  -F cv_file=@cv.pdf \
  -F "job_text=Junior UI/UX Designer ..."
```

الطلب `multipart/form-data`: ملف السيرة `cv_file` وإما `job_text` أو `job_file`. لو اتبعت الاتنين، الملف هو اللي بيتاخد.

## 3. Response / الرد

`200 OK`, JSON. Fields:

| Field | Meaning |
|---|---|
| `request_id` | Short id. Quote it when reporting a problem; it is in the service log. |
| `duration_seconds` | Time the analysis took. Expect 10 to 60 seconds, because two model calls run. |
| `job_title` | Title found in the job description. |
| `score.overall` | Final score, 0 to 100. |
| `score.status` | Stable machine value: `Accepted for Interview`, `Potentially Suitable`, `Needs Review`, `Rejected`, `Not Accepted (Seniority / Skill Gap)`. Use this for logic. |
| `score.meaning.ar` / `.en` | Text to show the user for that status. |
| `score.fit_level`, `score.summary`, `score.evaluation_coverage`, `score.seniority_warning` | Extra context. Coverage is the share of the weights backed by requirements the job actually gave. |
| `score.relevance.score` / `score.relevance.gate` | How close the CV is to the job (the weighted average of the skills and responsibilities scores) and the multiplier it puts on experience and education. `gate` is `1` at relevance 50 or above; below that it is `(relevance / 50)²`. When `gate` is below 1 the overall score is **lower** than the four sub-scores added with their weights, by design. |
| `score.explanation` | How the overall score is built: per axis `score`, `weight_percent`, `gate_multiplier`, `points` and `max_points`, then `points_total` (equals `score.overall` up to rounding) and `reasons_score_is_not_higher`, a short list of plain reasons. It only explains the score, it does not change it. |
| `sub_scores.{skills,responsibilities,experience,education}` | `score` (0 to 100), `weight_percent` (45, 25, 20, 10) and a one-line `details`. |
| `skills.matched / review / missing` | One item per required skill: `requirement`, `matched_with`, `method`, `reason`, and for compound requirements `parts.found` / `parts.missing`. `review` means partly found, needs a human look. |
| `skills.optional_matched / optional_missing` | Nice-to-have skills. |
| `learning_resources` | `type` (`recommendations` or `encouragement`), `message`, and `links[]` with `skill`, `explanation` (Arabic), `name`, `url`. |
| `candidate` | Extracted data: `contact`, `skills`, `soft_skills`, `education`, `experience`, `projects`, `certifications`, `added_from_text` (items added by the text check, not the model). |
| `job` | What was read from the job description: `required_skills`, `preferred_skills`, `responsibilities`, `education_requirements`, `required_experience_years`, `seniority_level`, `provider`. |

Real example (a test CV and job description, produced by a real HTTP request to the running service; model calls were replaced by fixtures because the build machine has no provider keys, so the matching, scoring, advisor and response code are the real ones):

```json
{
  "request_id": "395a370df237",
  "duration_seconds": 3.3,
  "job_title": "Junior UI/UX Designer",
  "score": {
    "overall": 74.01,
    "status": "Potentially Suitable",
    "fit_level": "Good Match",
    "meaning": {
      "ar": "مناسب مبدئيًا",
      "en": "Potentially suitable"
    },
    "evaluation_coverage": "80%",
    "seniority_warning": null,
    "relevance": {
      "score": 64.73,
      "gate": 1.0
    },
    "summary": "Candidate achieved an overall match score of 74.01% (Good Match). Skills: 75.0%, Responsibilities: 46.23%, Experience: 100.0%, Education: 87.04%."
  },
  "sub_scores": {
    "skills": {
      "score": 75.0,
      "weight_percent": 45,
      "details": "Matched 5/8 required skills (2 partial/review)."
    },
    "responsibilities": {
      "score": 46.23,
      "weight_percent": 25,
      "details": "Average semantic responsibility alignment: 0.46"
    },
    "experience": {
      "score": 100.0,
      "weight_percent": 20,
      "details": "No minimum experience years required."
    },
    "education": {
      "score": 87.04,
      "weight_percent": 10,
      "details": "Degree level match: 100.0%, Field match: 67.6%"
    }
  },
  "skills": {
    "matched": [
      {
        "requirement": "Strong portfolio showing web or mobile product work",
        "matched_with": "a portfolio link or label",
        "method": "portfolio",
        "reason": "The CV shows a portfolio link or label, which covers 'Strong portfolio showing web or mobile product work'."
      },
      {
        "requirement": "User research",
        "matched_with": "User Research",
        "method": "exact",
        "reason": "CV lists 'User Research'."
      },
      {
        "requirement": "Usability testing",
        "matched_with": "Usability Testing",
        "method": "exact",
        "reason": "CV lists 'Usability Testing'."
      },
      {
        "requirement": "Communication skills",
        "matched_with": "Communication",
        "method": "alias",
        "reason": "'Communication' is the same skill as 'Communication skills'."
      },
      {
        "requirement": "Attention to detail",
        "matched_with": "Attention to Detail",
        "method": "exact",
        "reason": "CV lists 'Attention to Detail'."
      }
    ],
    "review": [
      {
        "requirement": "Figma (auto layout, components, variants)",
        "matched_with": "Figma",
        "method": "compound",
        "reason": "Partial: 'Figma' found; found components; not found: auto layout, variants.",
        "parts": {
          "found": [
            "components"
          ],
          "missing": [
            "auto layout",
            "variants"
          ]
        }
      },
      {
        "requirement": "Design principles (typography, color, spacing, accessibility)",
        "matched_with": null,
        "method": "compound",
        "reason": "Partial: 'Design principles' not found; found typography, spacing; not found: color, accessibility.",
        "parts": {
          "found": [
            "typography",
            "spacing"
          ],
          "missing": [
            "color",
            "accessibility"
          ]
        }
      }
    ],
    "missing": [
      {
        "requirement": "Support Arabic and English (RTL and LTR) versions",
        "matched_with": null,
        "method": null,
        "reason": "No CV skill matches; closest is 'Typography' (0.16), below the 0.55 review threshold.",
        "similarity": 0.16
      }
    ],
    "optional_matched": [],
    "optional_missing": [
      "Arabic RTL design",
      "Prototyping in Figma",
      "HTML",
      "CSS"
    ]
  },
  "learning_resources": {
    "type": "recommendations",
    "message": "تم تحديد 3 مهارات تحتاج إلى تطوير أو توضيح في الـ CV لوظيفة Junior UI/UX Designer:",
    "links": [
      {
        "skill": "Support Arabic and English (RTL and LTR) versions",
        "explanation": "بناء Design Systems متكاملة وتصميم واجهات متجاوبة تدعم العربية (RTL) والإنجليزية يرفع جودة وتناسق المنتجات الرقمية.",
        "name": "Official Guide (m3.material.io)",
        "url": "https://m3.material.io/foundations"
      },
      {
        "skill": "Figma (auto layout, components, variants)",
        "explanation": "إتقان خصائص Figma المتقدمة مثل Auto Layout وVariables وDev Mode أساسي لتسليم التصميمات للمبرمجين وبناء أنظمة تصميم احترافية.",
        "name": "Official Guide (help.figma.com)",
        "url": "https://help.figma.com/hc/en-us/categories/360002051613-Get-started"
      },
      {
        "skill": "Design principles (typography, color, spacing, accessibility)",
        "explanation": "بناء Design Systems متكاملة وتصميم واجهات متجاوبة تدعم العربية (RTL) والإنجليزية يرفع جودة وتناسق المنتجات الرقمية.",
        "name": "Official Guide (m3.material.io)",
        "url": "https://m3.material.io/foundations"
      }
    ]
  },
  "candidate": {
    "contact": null,
    "skills": [
      "Figma",
      "Adobe XD",
      "Wireframing",
      "Prototyping",
      "Typography",
      "Layout and Spacing",
      "User Research",
      "Usability Testing"
    ],
    "soft_skills": [
      "Communication",
      "Teamwork",
      "Attention to Detail"
    ],
    "education": [
      {
        "degree": "Bachelor of Computer Science",
        "institution": "Example University",
        "dates": "2022 - 2026",
        "grade": null
      }
    ],
    "experience": [],
    "projects": [
      {
        "name": "Food delivery app",
        "description": [
          "Designed screens in Figma using reusable components",
          "Ran usability testing with five users"
        ]
      },
      {
        "name": "Portfolio website",
        "description": [
          "Built a responsive layout with consistent typography and spacing in Figma"
        ]
      }
    ],
    "certifications": [],
    "added_from_text": {},
    "ai_extraction_status": null
  },
  "job": {
    "provider": "Fixture",
    "required_skills": [
      "Strong portfolio showing web or mobile product work",
      "Figma (auto layout, components, variants)",
      "Design principles (typography, color, spacing, accessibility)",
      "User research",
      "Usability testing",
      "Communication skills",
      "Attention to detail",
      "Support Arabic and English (RTL and LTR) versions"
    ],
    "preferred_skills": [
      "Arabic RTL design",
      "Prototyping in Figma",
      "HTML",
      "CSS"
    ],
    "responsibilities": [
      "Create user flows, wireframes and high-fidelity UI designs in Figma",
      "Turn product requirements into clear, usable interfaces",
      "Contribute to and maintain our design system and component library",
      "Conduct usability tests and turn findings into design improvements",
      "Design responsive layouts for web and mobile",
      "Work with developers to make sure designs are implemented correctly"
    ],
    "education_requirements": [
      "Bachelor's degree in Design, Computer Science, or a related field, or equivalent practical experience"
    ],
    "required_experience_years": null,
    "seniority_level": "Junior"
  }
}
```

الرد JSON فيه: الدرجة النهائية ومعناها بالعربي والإنجليزي، الدرجات الأربع بأوزانها، المهارات (متطابقة / تحتاج مراجعة / ناقصة) مع سبب كل واحدة، مصادر التعلم، وبيانات المرشحة المستخرجة. للمنطق في البرنامج استخدموا `score.status`، ولعرض النص للمستخدم استخدموا `score.meaning`.

### Why the total can be lower than the sub-scores / ليه النسبة أقل من مجموع الدرجات

Experience (20) and education (10) only count in proportion to relevance, which is the weighted average of the skills (45) and responsibilities (25) scores, using only the axes the job actually gave requirements for. At relevance 50 or above they count fully (`gate` = 1). Below 50 they are multiplied by `(relevance / 50)²`, so a CV from another field cannot collect 30 points from experience and education it never earned. Weights (45/25/20/10), thresholds and statuses are unchanged.

درجة الخبرة والتعليم بتتحسب بنسبة من وزنها حسب ملاءمة السيرة للوظيفة. لو الملاءمة 50% أو أكتر بيتحسبوا كامل، ولو أقل بيتضربوا في (الملاءمة ÷ 50)². عشان كده النسبة النهائية ممكن تكون أقل من مجموع الدرجات الأربع بأوزانها، والرد بيوضح المعامل في `score.relevance.gate`.

## 4. Errors / الأخطاء

Every error has the same body: `{"error": {"code": "...", "message": "..."}}`.

| HTTP | `code` | When | What to do |
|---|---|---|---|
| 400 | `empty_file` | `cv_file` has no bytes | Ask the user to pick the file again |
| 400 | `unreadable_file` | No text could be read (scanned image PDF, damaged file) | Ask for another file |
| 401 | `unauthorized` | `API_KEY` is set and the header is missing or wrong | Fix the header |
| 413 | `file_too_large` | File above `API_MAX_UPLOAD_MB` | Show the size limit |
| 413 | `too_many_pages` | PDF above `API_MAX_PDF_PAGES` | Ask for a shorter CV |
| 422 | `content_mismatch` | The content is not what the extension says (a renamed file) | Ask for the real file |
| 422 | `corrupt_file` / `encrypted_file` | Damaged file, or a password protected PDF | Ask for another file |
| 429 | `rate_limited` | Too many calls in a minute | Wait the seconds in the message |
| 503 | `api_key_not_configured` | `APP_ENV=production` and no `API_KEY` | Set `API_KEY` on the server |
| 415 | `unsupported_file_type` | Not PDF, DOCX or TXT | Show the allowed types |
| 422 | `missing_job_description` | No `job_text` and no `job_file` | Ask for the job description |
| 502 | `provider_failed` | Groq and Gemini both failed (key, quota, network) | Retry later, check `/health` and the keys |
| 502 | `cv_extraction_failed` | The model returned nothing for the CV | Retry once |
| 504 | `timeout` | Longer than `API_TIMEOUT_SECONDS` | Retry; raise the limit if it keeps happening |
| 500 | `internal_error` | Unexpected | Send the `request_id` to the owner of the matching service |

كل الأخطاء بنفس الشكل `{"error": {"code", "message"}}`. الأكواد في الجدول فوق.

## 5. What the backend and frontend need to know / ملاحظات للباك إند والفرونت إند

- **Slow call.** One request takes 10 to 60 seconds. Use a client timeout of at least 130 seconds, show a progress state, and do not retry automatically on a timeout (it costs two model calls).
- **Stateless.** The service stores nothing. Save the response yourself if you need history. Uploaded files are deleted after the request.
- **Not byte-identical between runs.** The models are run at temperature 0 with a fixed seed, but providers do not promise identical output, so a requirement can be worded differently and move the score by a few points. Do not treat two runs as exact duplicates.
- **Personal data.** `candidate.contact` holds the email and phone from the CV. Protect the response like any personal data and do not log it.
- **Do not duplicate the logic.** Weights, thresholds and statuses live in `matching_engine.py`. The frontend should only display `score`, `sub_scores`, `skills` and `learning_resources`.
- **Text is Arabic and English.** `score.meaning` has both; `learning_resources` text is Arabic; `reason` fields are English. Render the page RTL.
- **Concurrency.** `API_WORKERS` analyses run at once; others wait. Scale by running more instances.
- **Provider keys** are only read from environment variables. Rotate them in the host settings, not in the repo.

- المكالمة بطيئة: من 10 لـ 60 ثانية. خلّوا الـ timeout عند العميل 130 ثانية على الأقل، واعرضوا حالة تحميل، ومتعيدوش المحاولة تلقائياً عند الـ timeout.
- الخدمة مش بتخزن حاجة: احفظوا الرد عندكم لو محتاجين سجل.
- النتيجة ممكن تتغير بنقاط قليلة بين تشغيلتين لنفس الملفين لأن النماذج مش بتضمن نفس الصياغة حرفياً.
- بيانات المرشحة الشخصية (الإيميل والتليفون) موجودة في `candidate.contact`، اتعاملوا معاها كبيانات حساسة ومتسجلوهاش في اللوج.
- منطق الأوزان والحدود في `matching_engine.py` بس. الفرونت يعرض الرد من غير ما يعيد الحساب.
- النصوص عربي وإنجليزي: `score.meaning` بالاتنين، مصادر التعلم بالعربي، و`reason` بالإنجليزي. اعرضوا الصفحة RTL.
- المفاتيح من متغيرات البيئة بس.
