# Ten expected answers for independent review

These are gold answers only. No model output and no score appears here, so the review is of the
expected answers themselves. Each item shows the text it is written from, then what we recorded as correct.
If an answer looks wrong, say which item and why; the label is changed in its own commit before the next run.

## 1. CV C01: dates inside a single paragraph

Text (the whole employment history is one paragraph):

```
Candidate C01
Backend Engineer
Email: candidate.c01@example.com

SUMMARY
Backend engineer with six years building Python services for logistics and payments.

EDUCATION
B.Sc. in Computer Science, Fictional Institute of Technology, 2019

EXPERIENCE
Backend Engineer at Northwind Freight (fictional) from Mar 2020 - Present. Before that, Junior Developer at Bluebird Pay (fictional) from Jul 2019 - Feb 2020. I worked on Python services, FastAPI and Django REST APIs, PostgreSQL, Docker containers on AWS and Linux servers, and split a monolith into event-driven services with RabbitMQ.

SKILLS
- Python
- FastAPI
- Django
- REST APIs
- PostgreSQL
- Docker
- AWS
- Linux
- RabbitMQ
```

Expected experience entries:

- Backend Engineer at Northwind Freight (fictional), dates as written "Mar 2020 - Present", 81 months (6.8 years)
- Junior Developer at Bluebird Pay (fictional), dates as written "Jul 2019 - Feb 2020", 8 months (0.7 years)

Expected total: 89 months (7.4 years).

Why: the two jobs do not overlap, and the open end runs to the last completed month before the reference month (Nov 2026).

## 2. CV C02: season dates

Expected experience entries:

- UX Designer at Fictional Retail Co, "Sep 2023 - Present", 39 months (3.2 years)
- UX Intern at Fictional Bank, "Summer 2022", 3 months (0.2 years) (season, counted as its three calendar months)
- UI Design Intern at Fictional Studio, "Fall 2021", 3 months (0.2 years) (season, counted as its three calendar months)

Expected total: 45 months (3.8 years).

Why: Summer 2022 is Jun-Aug and Fall 2021 is Sep-Nov, three months each. This is an approximation and the CV does not give the exact months.

## 3. CV C03: dates that cannot be read

Text of the experience section:

```
B
a
c
k
e
n
d
 
D
e
v
e
l
o
p
e
r
 
-
 
F
i
c
t
i
o
n
a
l
 
L
o
g
i
s
t
i
c
s
 
(
2
0
2
0
 
-
 
u
n
k
n
o
w
n
)


-
 
B
u
i
l
t
 
D
j
a
n
g
o
 
s
e
r
v
i
c
e
s
 
o
n
 
P
o
s
t
g
r
e
S
Q
L


-
 
D
e
p
l
o
y
e
d
 
w
i
t
h
 
D
o
c
k
e
r
 
o
n
 
L
i
n
u
x
 
s
e
r
v
e
r
s


P
y
t
h
o
n
 
D
e
v
e
l
o
p
e
r
 
-
 
F
i
c
t
i
o
n
a
l
 
R
e
t
a
i
l
 
(
k
n
o
w
l
e
d
g
e
 
o
f
 
p
a
y
m
e
n
t
s
)


-
 
W
r
o
t
e
 
R
E
S
T
 
A
P
I
s
 
a
n
d
 
i
n
t
e
r
n
a
l
 
t
o
o
l
i
n
g
```

Expected experience entries:

- Backend Developer at Fictional Logistics, "2020 - unknown", no single number (the dates do not support one)
- Python Developer at Fictional Retail, "knowledge of payments", no single number (the dates do not support one)

Expected total: no single number.

Why: "2020 - unknown" has no readable end date, and the second entry carries no dates at all. The CV does not support one experience figure, so the expected answer says the dates are unreadable instead of guessing.

## 4. CV C05: two jobs that overlap

Expected experience entries:

- Senior Backend Engineer at Fictional Startup, "Jan 2022 - Present", 59 months (4.9 years)
- Backend Consultant at Fictional Consultancy, "Jan 2022 - Dec 2024", 36 months (3.0 years)

Expected total: 59 months (4.9 years) (the union of the two, so the overlap counts once).

Why: the consultancy started in the same month as the full-time role, so adding the two entries would count those months twice.

## 5. CV C09 against J12: a diploma against a degree requirement

Expected education entry:

```
D
i
p
l
o
m
a
 
i
n
 
W
e
b
 
D
e
v
e
l
o
p
m
e
n
t
,
 
F
i
c
t
i
o
n
a
l
 
C
o
l
l
e
g
e
,
 
2
0
2
2
```

The job (J12) asks for:

> Bachelor's degree in computer science or a related field

Expected answer for this case: **below** (Diploma against a bachelor's requirement.)

Why: a diploma is one level below a bachelor's degree, so the requirement is not met, even though the person has the frontend skills.

## 6. Job J9: required and preferred skills, responsibilities, requirements

Job text:

```
Data Analyst

Summary of the posting, paraphrased. A retail company hires a data analyst.

Responsibilities:
- Build dashboards and reports for the commercial team
- Write SQL against the warehouse and clean the data
- Analyse campaign and sales performance and explain the findings
- Work with marketing and finance on recurring reporting

Requirements:
- SQL
- Excel
- Power BI or Tableau
- Python for data analysis
- 3+ years in an analyst role

Nice to have:
- dbt
- Experience with A/B testing
- A statistics or economics background

Education:
- Bachelor's degree in a quantitative field
```

Expected extraction:

- **required_skills**: SQL; Excel; Power BI or Tableau; Python for data analysis
- **preferred_skills**: dbt; Experience with A/B testing; A statistics or economics background
- **responsibilities**: Build dashboards and reports for the commercial team; Write SQL against the warehouse and clean the data; Analyse campaign and sales performance and explain the findings; Work with marketing and finance on recurring reporting
- **experience_requirements**: 3+ years in an analyst role
- **education_requirements**: Bachelor's degree in a quantitative field

Why: "Power BI or Tableau" is one requirement written as an alternative, so it stays one item. "3+ years in an analyst role" is an experience requirement, not a skill.

## 7. Job J11: separating preferences from requirements

Expected extraction:

- **responsibilities**: Own the paid acquisition budget and report on return per channel; Plan campaigns with the content and design teams; Manage two marketing specialists and their priorities; Review funnel data and propose experiments
- **required_skills**: Google Ads or Meta Ads; SEO; Email marketing; Analytics tools such as GA4
- **preferred_skills**: Marketing automation; Budget ownership above 100k
- **experience_requirements**: 4+ years in digital marketing
- **education_requirements**: Bachelor's degree preferred

Why: the two items under "Nice to have" are preferences, not requirements. Education is a preference here ("preferred"), and the four years are an experience requirement.

## 8. Case C08-J5: expected verdict

CV: Candidate C08 · Computer Science Student · Email: candidate.c08@example.com

- Skills on the CV: Python, PyTorch, NLP, LLMs, RAG, Transformers, Git
- Experience: 4 months (0.3 years) across 1 entry
- Projects: RAG assistant for course notes, Arabic sentiment classifier
- Education: B.Sc. in Computer Science

Job asks for: Python, Large language models (LLMs), Retrieval augmented generation (RAG), REST APIs, Git, Interest in AI agents; Currently studying computer science, AI or a related field

Expected verdict: **suitable**

Why: Degree in progress, strong AI projects.

## 9. Case C11-J9: expected verdict

CV: Candidate C11 · Marketing Manager moving into analytics · Email: candidate.c11@example.com

- Skills on the CV: Excel, SQL, Tableau, Python, Stakeholder management
- Experience: 105 months (8.8 years) across 1 entry
- Projects: Sales dashboard, Churn analysis
- Education: B.A. in Business Administration

Job asks for: SQL, Excel, Power BI or Tableau, Python for data analysis; 3+ years; Bachelor's degree in a quantitative field

Expected verdict: **partial**

Why: Career changer: eight years of work, one year of analytics.

## 10. Case F22-J11: expected verdict

CV: Candidate F22 · Social Media Specialist · Email: candidate@example.com

- Skills on the CV: Social media, Content writing, Canva, Copywriting, Basic analytics
- Experience: 35 months (2.9 years) across 1 entry
- Education: B.A. in Communication, Fictional State University, 2024

Job asks for: Google Ads or Meta Ads, SEO, Email marketing, Analytics tools such as GA4; 4+ years; Bachelor's degree preferred

Expected verdict: **partial**

Why: Social media specialist: no paid ads and no SEO.
