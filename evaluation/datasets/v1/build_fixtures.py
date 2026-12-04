"""Writes the fictional CVs and cases.csv. Every person, company and project here is invented."""
import csv
from pathlib import Path

HERE = Path(__file__).parent
(HERE / "cvs").mkdir(exist_ok=True)

def en(name, title, summary, edu, jobs, projects, skills):
    out = [name, title, "Email: candidate@example.com", "", "SUMMARY", summary, "", "EDUCATION", edu, ""]
    if jobs:
        out += ["EXPERIENCE"]
        for t, co, span, bullets in jobs:
            out += [f"{t} - {co} ({span})"] + [f"- {b}" for b in bullets] + [""]
    if projects:
        out += ["PROJECTS"]
        for p, b in projects:
            out += [p] + [f"- {x}" for x in b]
        out += [""]
    out += ["SKILLS"] + [f"- {s}" for s in skills]
    return "\n".join(out) + "\n"

CVS = {}
CASES = []  # id, job, expected, field, level, language, note

def add(i, job, expected, field, level, lang, note, text):
    CVS[i] = text
    CASES.append((i, job, expected, field, level, lang, note))

S, P, N = "suitable", "partial", "not_suitable"

# ---- Backend vs J1 (senior Python backend, 5+ years)
add("F01", "J1", S, "backend", "senior", "en", "Senior Python backend, full match",
 en("Candidate F01", "Senior Backend Engineer", "Backend engineer with 8 years building Python services for logistics and payments.",
    "B.Sc. in Computer Science, Fictional State University, 2016",
    [("Senior Backend Engineer", "Northwind Freight (fictional)", "Mar 2020 - Present", ["Led a team of 5 engineers building FastAPI services handling 2M requests a day", "Designed event-driven services with RabbitMQ and PostgreSQL", "Deployed on AWS with Docker and mentored junior engineers"]),
     ("Backend Developer", "Bluebird Pay (fictional)", "Jul 2016 - Feb 2020", ["Built Django REST APIs and tuned PostgreSQL queries and indexes", "Moved the monolith to services on Docker"])],
    [], ["Python", "FastAPI", "Django", "REST APIs", "PostgreSQL", "Distributed systems", "Docker", "AWS", "Linux", "Redis"]))
add("F02", "J1", P, "backend", "mid", "en", "Mid-level Django developer, 3 years, missing distributed systems and cloud",
 en("Candidate F02", "Backend Developer", "Python developer with 3 years of experience building web APIs.",
    "B.Sc. in Computer Engineering, Fictional State University, 2021",
    [("Backend Developer", "Greenfield Retail (fictional)", "Sep 2021 - Present", ["Built Django REST APIs for an online store", "Wrote PostgreSQL queries and migrations", "Wrote unit tests with pytest"])],
    [], ["Python", "Django", "REST APIs", "PostgreSQL", "Git", "Linux"]))
add("F03", "J1", N, "backend", "junior", "en", "Junior with 6 months internship against a senior role",
 en("Candidate F03", "Junior Python Developer", "Recent graduate with a short internship in Python web development.",
    "B.Sc. in Computer Science, Fictional State University, 2026",
    [("Python Intern", "Lakeside Apps (fictional)", "Jan 2026 - Jun 2026", ["Fixed bugs in a Flask application", "Wrote small REST endpoints"])],
    [("Todo API", ["Built a REST API with Flask and SQLite"])], ["Python", "Flask", "SQL", "Git"]))
add("F04", "J1", P, "backend", "senior", "en", "Senior Java backend, adjacent stack, no Python",
 en("Candidate F04", "Senior Java Backend Engineer", "Backend engineer with 9 years on Java and Spring services.",
    "B.Sc. in Software Engineering, Fictional State University, 2015",
    [("Senior Java Engineer", "Harbor Systems (fictional)", "Jan 2019 - Present", ["Led design of event-driven Spring Boot services with Kafka", "Tuned PostgreSQL schemas and queries", "Ran services on Kubernetes and AWS"]),
     ("Java Developer", "Orbit Soft (fictional)", "Aug 2015 - Dec 2018", ["Built REST APIs with Spring and PostgreSQL"])],
    [], ["Java", "Spring Boot", "REST APIs", "PostgreSQL", "Kafka", "Distributed systems", "Docker", "Kubernetes", "AWS", "Linux"]))
add("F05", "J1", N, "data", "senior", "en", "Senior data scientist, adjacent field, no service work",
 en("Candidate F05", "Senior Data Scientist", "Data scientist with 6 years building forecasting and churn models.",
    "M.Sc. in Statistics, Fictional State University, 2018",
    [("Senior Data Scientist", "Sunrise Analytics (fictional)", "Jan 2020 - Present", ["Built churn models with scikit-learn and XGBoost", "Presented results to management with dashboards"]),
     ("Data Analyst", "Sunrise Analytics (fictional)", "Sep 2018 - Dec 2019", ["Wrote SQL reports and Python notebooks"])],
    [], ["Python", "SQL", "scikit-learn", "XGBoost", "Pandas", "Tableau", "Statistics"]))
add("F06", "J1", N, "marketing", "senior", "en", "Marketing manager against a backend role",
 en("Candidate F06", "Marketing Manager", "Marketing manager with 7 years running brand and paid campaigns.",
    "B.A. in Business Administration, Fictional State University, 2017",
    [("Marketing Manager", "Pinecrest Foods (fictional)", "Jan 2021 - Present", ["Managed a 100k monthly ad budget on Google and Meta", "Led a team of 4 marketers"]),
     ("Marketing Executive", "Pinecrest Foods (fictional)", "Jul 2017 - Dec 2020", ["Ran email campaigns and social media"])],
    [], ["Google Ads", "Meta Ads", "SEO", "Email marketing", "Copywriting", "Google Analytics"]))

# ---- UI/UX vs J2 (UI/UX designer, 3+ years)
add("F07", "J2", S, "uiux", "mid", "en", "UI/UX designer, 4 years, full match",
 en("Candidate F07", "Product Designer", "Product designer with 4 years designing web and mobile apps.",
    "B.A. in Interaction Design, Fictional Design College, 2022",
    [("Product Designer", "Clearpath Apps (fictional)", "Feb 2022 - Present", ["Designed wireframes, prototypes and high-fidelity screens in Figma", "Ran user interviews and usability tests and wrote up findings", "Built and maintained a design system with components and guidelines", "Checked designs against WCAG accessibility guidance and handed specs to developers"])],
    [("Budget app redesign", ["End-to-end case study from research to launch, in portfolio"])],
    ["Figma", "Wireframing", "Prototyping", "User research", "Usability testing", "Design systems", "Accessibility", "English (fluent)"]))
add("F08", "J2", P, "uiux", "junior", "en", "Junior designer, 1 year, little research or design system work",
 en("Candidate F08", "Junior UI Designer", "Designer with 1 year of experience creating app screens.",
    "B.A. in Graphic Design, Fictional Design College, 2025",
    [("UI Designer", "Tinyrocket Studio (fictional)", "Oct 2025 - Present", ["Designed mobile screens in Figma", "Made clickable prototypes"])],
    [("Portfolio app concept", ["Three screens designed and prototyped in Figma"])], ["Figma", "Prototyping", "Wireframing"]))
add("F09", "J2", P, "design", "mid", "en", "Graphic designer, adjacent field, no UX practice",
 en("Candidate F09", "Graphic Designer", "Graphic designer with 4 years in branding and print.",
    "B.A. in Graphic Design, Fictional Design College, 2022",
    [("Graphic Designer", "Brightline Print (fictional)", "Jan 2022 - Present", ["Designed logos, brochures and packaging", "Prepared print-ready files"])],
    [], ["Photoshop", "Illustrator", "InDesign", "Branding", "Typography", "Basic Figma"]))
add("F10", "J2", N, "backend", "mid", "en", "Backend developer against a design role",
 en("Candidate F10", "Backend Developer", "Backend developer with 4 years in Python and Go.",
    "B.Sc. in Computer Science, Fictional State University, 2022",
    [("Backend Developer", "Granite Cloud (fictional)", "Jan 2022 - Present", ["Built REST APIs in Go and Python", "Managed PostgreSQL databases"])],
    [], ["Python", "Go", "REST APIs", "PostgreSQL", "Docker"]))
add("F11", "J2", P, "uiux", "mid", "en", "UX researcher, strong research, little UI or Figma",
 en("Candidate F11", "UX Researcher", "UX researcher with 5 years running studies for software products.",
    "M.A. in Human-Computer Interaction, Fictional State University, 2021",
    [("UX Researcher", "Maple Software (fictional)", "Jan 2021 - Present", ["Ran user interviews, surveys and usability tests", "Synthesised findings into personas and journey maps", "Worked with designers on accessibility reviews"])],
    [], ["User research", "Usability testing", "Interviews", "Surveys", "Accessibility", "Basic Figma"]))

# ---- Design systems vs J3
add("F12", "J3", S, "uiux", "senior", "en", "Senior designer with design system and B2B experience",
 en("Candidate F12", "Senior Product Designer", "Senior designer with 8 years designing B2B software and design systems.",
    "B.Sc. in Human-Computer Interaction, Fictional State University, 2018",
    [("Senior Product Designer", "Stackline Software (fictional)", "Jan 2021 - Present", ["Owned the design system: components, tokens and atomic design guidelines", "Designed and prototyped complex enterprise dashboards", "Ran usability tests and iterated with product and engineering", "Led accessibility improvements across the product"]),
     ("UX Designer", "Stackline Software (fictional)", "Jul 2018 - Dec 2020", ["Designed B2B admin tools and workflows"])],
    [], ["Design systems", "Design tokens", "Atomic design", "Figma", "Prototyping", "Usability testing", "Accessibility", "B2B enterprise UX"]))
add("F13", "J3", N, "uiux", "junior", "en", "Junior designer against a senior design-system role",
 en("Candidate F13", "Junior UX Designer", "UX designer with 1 year of experience on mobile apps.",
    "B.Sc. in Computer Science, Fictional State University, 2025",
    [("UX Designer", "Tinyrocket Studio (fictional)", "Sep 2025 - Present", ["Designed mobile app screens in Figma", "Ran two small usability tests"])],
    [], ["Figma", "Prototyping", "User research"]))

# ---- Data / AI
add("F14", "J4", S, "data", "junior", "en", "Junior data scientist, full match",
 en("Candidate F14", "Junior Data Scientist", "Data scientist with 1.5 years of experience in analytics pipelines and machine learning.",
    "B.Sc. in Statistics, Fictional State University, 2025",
    [("Data Scientist", "Riverbend Media (fictional)", "Jun 2025 - Present", ["Built Airflow pipelines that load campaign data into SQL tables", "Trained scikit-learn classification and clustering models for audience groups", "Built dashboards in Tableau and presented findings to the sales team", "Prototyped a text classification workflow with embeddings"])],
    [], ["Python", "SQL", "scikit-learn", "Machine learning", "Airflow", "dbt", "Tableau", "Data visualisation"]))
add("F15", "J4", P, "data", "junior", "en", "Data analyst, SQL and BI but little Python or machine learning",
 en("Candidate F15", "Data Analyst", "Data analyst with 2 years of experience in reporting.",
    "B.Com. in Business, Fictional State University, 2024",
    [("Data Analyst", "Copperfield Retail (fictional)", "Jan 2024 - Present", ["Wrote SQL queries for weekly sales reports", "Built Power BI dashboards", "Presented results to managers"])],
    [], ["SQL", "Power BI", "Excel", "Data visualisation", "Basic Python"]))
add("F16", "J4", P, "data", "junior", "en", "Fresh graduate with ML projects, no SQL or pipelines",
 en("Candidate F16", "Machine Learning Graduate", "Recent graduate focused on machine learning projects.",
    "B.Sc. in Mathematics, Fictional State University, 2026",
    [], [("Image classifier", ["Trained a CNN with Python and PyTorch on a public dataset"]), ("House price model", ["Built regression models with scikit-learn and compared them"])],
    ["Python", "scikit-learn", "PyTorch", "Machine learning", "Pandas"]))
add("F17", "J4", N, "finance", "senior", "en", "Accountant against a data science role",
 en("Candidate F17", "Senior Accountant", "Accountant with 8 years in audit and bookkeeping.",
    "B.Com. in Accounting, Fictional State University, 2018",
    [("Senior Accountant", "Oakwood Trading (fictional)", "Jan 2020 - Present", ["Prepared monthly financial statements", "Led year-end audits"])],
    [], ["Excel", "Accounting software", "Audit", "Tax"]))
add("F18", "J5", S, "ai", "student", "en", "CS student with NLP, LLM and RAG projects",
 en("Candidate F18", "AI Engineering Student", "Computer science student building language model applications.",
    "B.Sc. in Computer Science (in progress, final year), Fictional State University",
    [], [("Document question answering bot", ["Built a RAG chatbot with Python, FAISS and a large language model", "Exposed it through a FastAPI REST API"]), ("Sentiment classifier", ["Trained a text classifier and measured accuracy and errors"])],
    ["Python", "LLMs", "RAG", "FAISS", "FastAPI", "REST APIs", "Git"]))
add("F19", "J5", N, "frontend", "student", "en", "Frontend student with no AI work",
 en("Candidate F19", "Frontend Student", "Computer science student who builds websites.",
    "B.Sc. in Computer Science (in progress, 3rd year), Fictional State University",
    [], [("Portfolio site", ["Built with React and CSS"]), ("Weather app", ["Used a public weather API with JavaScript"])],
    ["JavaScript", "React", "HTML", "CSS", "Git"]))
AR_AI = """مرشح F20
طالب هندسة ذكاء اصطناعي

ملخص
طالب في السنة الأخيرة بكلية الحاسبات يعمل على مشاريع نماذج اللغة الكبيرة ومعالجة اللغة العربية.

التعليم
بكالوريوس علوم الحاسب (السنة الأخيرة)، جامعة وهمية

المشاريع
شات بوت للأسئلة والأجوبة من ملفات PDF
- بنيت نظام RAG باستخدام Python و FAISS ونموذج لغوي كبير
- ربطته بواجهة REST API باستخدام FastAPI
تحليل مشاعر النصوص العربية
- درّبت نموذج تصنيف نصوص وقست الدقة وحللت الأخطاء

المهارات
- Python
- LLMs
- RAG
- FAISS
- FastAPI
- REST APIs
- Git
"""
add("F20", "J5", S, "ai", "student", "ar", "Arabic CV, AI student, English job", AR_AI)

# ---- Marketing
add("F21", "J6", S, "marketing", "mid", "en", "Digital marketer, 3 years, full match",
 en("Candidate F21", "Digital Marketing Specialist", "Digital marketer with 3 years running paid and organic campaigns for online shops.",
    "B.A. in Marketing, Fictional State University, 2023",
    [("Digital Marketing Specialist", "Citrus Commerce (fictional)", "Jan 2023 - Present", ["Managed Google Ads and Meta Ads budgets and cut cost per acquisition by 25 percent", "Did keyword research with Semrush and Search Console and wrote on-page SEO", "Set up Google Analytics 4 and Tag Manager conversion tracking", "Ran email campaigns in Mailchimp and wrote ad copy", "Reported weekly on cost per acquisition"])],
    [], ["Google Ads", "Meta Ads", "SEO", "Semrush", "Google Analytics 4", "Tag Manager", "Mailchimp", "Copywriting"]))
add("F22", "J6", P, "marketing", "mid", "en", "Social media specialist, no paid ads or SEO",
 en("Candidate F22", "Social Media Specialist", "Social media specialist with 2 years of content and community work.",
    "B.A. in Communication, Fictional State University, 2024",
    [("Social Media Specialist", "Daisy Cafe Group (fictional)", "Jan 2024 - Present", ["Planned the content calendar for three channels", "Wrote posts and replied to the community", "Reported monthly reach and engagement"])],
    [], ["Social media", "Content writing", "Canva", "Copywriting", "Basic analytics"]))
add("F23", "J6", N, "sales", "mid", "en", "Sales representative against a marketing role",
 en("Candidate F23", "Sales Representative", "Sales representative with 3 years in field sales.",
    "B.A. in Business, Fictional State University, 2023",
    [("Sales Representative", "Ironside Tools (fictional)", "Jan 2023 - Present", ["Visited retail clients and met monthly sales targets", "Managed a customer list in a CRM"])],
    [], ["Negotiation", "CRM", "Customer service", "Excel"]))
AR_MK = """مرشح F24
أخصائي تسويق رقمي

ملخص
أخصائي تسويق رقمي بخبرة 4 سنوات في إدارة الحملات الإعلانية للمتاجر الإلكترونية.

التعليم
بكالوريوس تجارة - تسويق، جامعة وهمية، 2022

الخبرة
أخصائي تسويق رقمي - شركة نخلة للتجارة (وهمية) (يناير 2022 - الآن)
- إدارة حملات ميتا وجوجل بميزانيات شهرية وتحسين تكلفة الاكتساب
- تحليل نتائج الحملات في جداول البيانات وإعداد تقارير أسبوعية
- استخدام أدوات أتمتة التسويق لإرسال رسائل البريد والواتساب
- كتابة إعلانات بالعربية والإنجليزية
- إدارة جدول الحملات مع فريق التصميم

المهارات
- Meta Ads
- Google Ads
- Google Analytics
- Excel
- أتمتة التسويق
- كتابة المحتوى بالعربية والإنجليزية
- إدارة المشاريع
"""
add("F24", "J8", S, "marketing", "mid", "ar", "Arabic CV, digital marketer, Arabic job", AR_MK)
AR_GD = """مرشح F25
مصمم جرافيك

ملخص
مصمم جرافيك بخبرة 4 سنوات في الهوية البصرية والمطبوعات.

التعليم
بكالوريوس فنون تطبيقية، جامعة وهمية، 2022

الخبرة
مصمم جرافيك - مطبعة الأفق (وهمية) (يناير 2022 - الآن)
- تصميم الشعارات والبروشورات وعبوات المنتجات
- تجهيز الملفات للطباعة

المهارات
- Photoshop
- Illustrator
- InDesign
- الهوية البصرية
"""
add("F25", "J8", N, "design", "mid", "ar", "Arabic CV, graphic designer, marketing job", AR_GD)
AR_SM = """مرشح F26
أخصائي سوشيال ميديا

ملخص
أخصائي سوشيال ميديا بخبرة سنتين في صناعة المحتوى وإدارة الصفحات.

التعليم
بكالوريوس إعلام، جامعة وهمية، 2024

الخبرة
أخصائي سوشيال ميديا - مجموعة الورد للمطاعم (وهمية) (يناير 2024 - الآن)
- تخطيط جدول المحتوى لثلاث صفحات
- كتابة المنشورات والرد على المتابعين
- إعداد تقرير شهري بالوصول والتفاعل

المهارات
- إدارة السوشيال ميديا
- كتابة المحتوى
- Canva
- الكتابة بالعربية والإنجليزية
"""
add("F26", "J8", P, "marketing", "mid", "ar", "Arabic CV, social media only, no paid ads", AR_SM)

# ---- Node backend, Arabic job
AR_NODE = """مرشح F27
مهندس باك اند

ملخص
مهندس باك اند بخبرة 3 سنوات في بناء واجهات برمجية بـ Node.js.

التعليم
بكالوريوس علوم الحاسب، جامعة وهمية، 2023

الخبرة
مهندس باك اند - شركة النيل للبرمجيات (وهمية) (فبراير 2023 - الآن)
- بناء خدمات REST و GraphQL باستخدام Node.js و TypeScript
- التعامل مع PostgreSQL و MongoDB
- كتابة اختبارات آلية باستخدام Jest
- تنفيذ المصادقة والصلاحيات باستخدام JWT
- مراجعة الكود مع الفريق عبر Git

المهارات
- Node.js
- TypeScript
- REST APIs
- GraphQL
- PostgreSQL
- MongoDB
- Jest
- Git
"""
add("F27", "J7", S, "backend", "mid", "ar", "Arabic CV, Node.js backend, Arabic job", AR_NODE)
add("F28", "J7", P, "backend", "mid", "en", "PHP/Laravel developer, adjacent stack",
 en("Candidate F28", "PHP Developer", "Backend developer with 3 years in PHP and Laravel.",
    "B.Sc. in Computer Science, Fictional State University, 2023",
    [("PHP Developer", "Falcon Web (fictional)", "Feb 2023 - Present", ["Built REST APIs with Laravel and MySQL", "Wrote PHPUnit tests", "Handled login and roles for client sites"])],
    [], ["PHP", "Laravel", "REST APIs", "MySQL", "PHPUnit", "Git"]))
AR_ACC = """مرشح F29
محاسب

ملخص
محاسب بخبرة 4 سنوات في الحسابات العامة.

التعليم
بكالوريوس تجارة - محاسبة، جامعة وهمية، 2022

الخبرة
محاسب - شركة السهم للتجارة (وهمية) (يناير 2022 - الآن)
- إعداد القوائم المالية الشهرية
- مراجعة الفواتير والمصروفات

المهارات
- Excel
- برامج المحاسبة
- الضرائب
"""
add("F29", "J7", N, "finance", "mid", "ar", "Arabic CV, accountant, backend job", AR_ACC)
add("F30", "J7", P, "backend", "senior", "en", "Senior Python backend, strong engineer but different stack",
 en("Candidate F30", "Senior Python Engineer", "Backend engineer with 7 years in Python services and REST APIs.",
    "B.Sc. in Computer Science, Fictional State University, 2019",
    [("Senior Python Engineer", "Northwind Freight (fictional)", "Jan 2021 - Present", ["Built FastAPI services and REST APIs", "Designed PostgreSQL schemas", "Wrote automated tests with pytest"]),
     ("Python Developer", "Bluebird Pay (fictional)", "Jul 2019 - Dec 2020", ["Built Django REST APIs"])],
    [], ["Python", "FastAPI", "Django", "REST APIs", "PostgreSQL", "pytest", "Docker", "Git"]))

for i, t in CVS.items():
    (HERE / "cvs" / f"{i}.txt").write_text(t, encoding="utf-8")

with open(HERE / "cases.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["cv_id", "job_id", "expected", "field", "level", "language", "note"])
    w.writerows(CASES)
print(len(CASES), "cases")
