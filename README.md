CareerLens-AI (Updated & Fixed Edition)
نظام متكامل لتحليل السير الذاتية (PDF, DOCX, TXT) ومطابقتها مع توصيف الوظائف (Job Descriptions) وتقديم توصيات تعليمية مخصصة لكل التخصصات (UI/UX Design, Backend, Frontend, Mobile, Data/AI, DevOps, ERP/Odoo).
أهم التحديثات والإصلاحات المدمجة
استخراج الروابط المدمجة في الـ PDF (/Annots): استخراج روابط Behance وLinkedIn والمشاريع المدمجة خلف النصوص في ملفات PDF.
إصلاح استخراج أرقام الهواتف المصرية والدولية: التقاط صيغ 01012345678 و+201000000000 وكافة الصيغ الدولية، ودعم النقطة . في معرفات LinkedIn، وإضافة حقل portfolio.
توسيع قاموس المهارات (skill_extractor.py): دعم مهارات وأدوات UI/UX Design (Figma, Auto Layout, Wireframing, Prototyping, User Research, Design Systems, WCAG, Arabic RTL) بالإضافة لتخصصات البرمجة والبيانات.
تطوير محرك المطابقة (matching_engine.py): تقييم المهارات الفرعية للمتطلبات المركبة، وتنبيه فرق الأقدمية (Seniority Gap)، والتمييز بين الخبرة العملية والمشاريع الطلابية.
تحديث المستشار التعليمي (learning_advisor.py): دعم مصادر التعلم الرسمية للتصميم والبرمجة (Figma Help, Material Design 3, NN/g, W3C, Python, FastAPI, Docker, Odoo).
طريقة التشغيل

1. ثبّتي المكتبات:
   pip install -r requirements.txt
   (اختياري: لنسخة torch أخف على CPU، شغّلي pip install -r requirements-cpu.txt الأول)
2. انسخي .env.example إلى .env وحطي GEMINI_API_KEY و GROQ_API_KEY.
3. اعملي ملف .streamlit/secrets.toml فيه: APP_PASSWORD = "كلمة-السر"
4. شغّلي التطبيق:
   streamlit run app.py

تشغيل الاختبارات:
   pip install pytest
   pytest

كيف يُحسب السكور (How the score is computed)

السكور النهائي من 100 مجموع أربعة محاور بالأوزان دي (معرّفة في WEIGHTS داخل matching_engine.py):

| المحور | الوزن | بيقيس إيه |
|---|---|---|
| المهارات (skills) | 45% | المهارات المطلوبة اللي موجودة في الـ CV، ومعاها بونص لحد 10 نقاط للمهارات المفضلة |
| المسؤوليات (responsibilities) | 25% | تشابه كل نقطة في خبرات ومشاريع الـ CV مع مسؤوليات الوظيفة |
| الخبرة (experience) | 20% | سنين خبرة المرشح (من تواريخ الوظائف) مقابل المطلوب في الوظيفة |
| التعليم (education) | 10% | مستوى الدرجة (60%) وتطابق التخصص (40%) |

درجة الخبرة والتعليم بتتحسب بنسبة من وزنها حسب ملاءمة السيرة للوظيفة (متوسط درجة المهارات والمسؤوليات): لو الملاءمة 50% أو أكتر بيتحسبوا كامل، ولو أقل بيتضربوا في (الملاءمة ÷ 50)². عشان كده النسبة النهائية ممكن تكون أقل من مجموع الدرجات الأربع بأوزانها، والواجهة والـ API بيوضحوا المعامل ده (`relevance.gate`).

لو الوظيفة تطلب 3 سنين خبرة أو أكتر والمرشح عنده أقل من نصفها، بيظهر تحذير فجوة أقدمية (seniority_warning) والحالة بتبقى "Not Accepted". حقل evaluation_coverage بيوضح نسبة الأوزان اللي اتحسبت من متطلبات موجودة فعلاً في توصيف الوظيفة.
