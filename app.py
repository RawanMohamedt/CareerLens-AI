from __future__ import annotations

import hmac
import html
import logging
import os
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

import streamlit as st

import security
import ui


def _env_float(name: str, default: float) -> float:
    """Read a float setting, falling back to the default on a bad value
    instead of crashing at import time with a raw ValueError."""
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


# Every analysis is kept here as JSON: the CV text, the contact details and the
# result. The folder is git-ignored. Files older than OUTPUT_RETENTION_DAYS are
# deleted when the app starts and after each analysis (0 turns this off).
OUTPUT_DIR = Path("outputs")
OUTPUT_RETENTION_DAYS = _env_float("OUTPUT_RETENTION_DAYS", 7)
MAX_UPLOAD_BYTES = int(_env_float("API_MAX_UPLOAD_MB", 10) * 1024 * 1024)
LOG_FILE = Path("careerlens.log")
UPLOAD_TYPES = ["pdf", "docx", "txt"]
# Longest a single analysis may take before the page shows a retry message.
ANALYSIS_TIMEOUT_SECONDS = _env_float("ANALYSIS_TIMEOUT_SECONDS", 90)

SPECIALTIES = [
    "Python Backend Developer",
    "Flutter Developer",
    "Full Stack .NET Developer",
    "UI/UX Designer",
    "Machine Learning Engineer",
    "Data Analyst",
    "أخرى",
]

st.set_page_config(page_title="CareerLens", page_icon="📄", layout="centered")


# =====================================================
# 0a. Warm-up (runs once per server process, in the background)
# =====================================================

def _warm_up_models() -> None:
    """Load the heavy modules and models while the visitor is still on the login screen."""
    try:
        import main  # noqa: F401  (imports spaCy based skill extraction)
        import matching_engine
        from skill_extractor import get_nlp_model

        get_nlp_model()
        matching_engine.load_model()
    except Exception:
        # A failed warm-up only means the models load on first use instead.
        logging.getLogger("careerlens").warning("Model warm-up failed", exc_info=True)


@st.cache_resource(show_spinner=False)
def start_warm_up() -> bool:
    import threading

    threading.Thread(target=_warm_up_models, name="warm-up", daemon=True).start()
    return True


start_warm_up()
security.purge_old_files(OUTPUT_DIR, OUTPUT_RETENTION_DAYS)


# =====================================================
# 0. Logging
# =====================================================

def get_logger() -> logging.Logger:
    logger = logging.getLogger("careerlens")

    if not logger.handlers:
        logger.setLevel(logging.INFO)

        handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)s | %(message)s"
            )
        )

        logger.addHandler(handler)
        logger.propagate = False

    # Emails, phone numbers and keys are removed from every log line.
    security.install_log_redaction("careerlens", "main", "ai_resume_extractor", "job_description_analyzer",
                                   "skill_extractor", "career_classifier")
    return logger


log = get_logger()


# =====================================================
# 1. Style
# =====================================================

st.markdown(f"<style>{ui.CSS}</style>", unsafe_allow_html=True)


# =====================================================
# 2. Password gate
# =====================================================

def check_password() -> bool:
    if st.session_state.get("authenticated"):
        return True

    try:
        expected = str(st.secrets["APP_PASSWORD"])
    except Exception:
        log.error("APP_PASSWORD is not set in .streamlit/secrets.toml")
        st.error(
            "كلمة السر مش متظبطة على السيرفر. اعملي ملف .streamlit/secrets.toml "
            "وحطي فيه APP_PASSWORD (فيه ملف مثال جنبه)."
        )
        return False

    password = st.text_input("كلمة السر", type="password")

    if password:
        if hmac.compare_digest(password.encode("utf-8"), expected.encode("utf-8")):
            st.session_state["authenticated"] = True
            log.info("Login success")
            st.rerun()
        else:
            log.warning("Login failed")
            st.error("كلمة السر غلط")

    return False


if not check_password():
    st.stop()


# =====================================================
# 3. Heavy imports (after login only)
# =====================================================

with st.spinner("جاري تحميل النظام..."):
    from main import analyze_cv, _write_json_atomic

    from cv_extractor import (
        extract_text_from_cv as extract_text
    )

    from job_description_analyzer import analyze_job_description
    from matching_engine import match_cv_to_job
    from parallel import AnalysisTimeout, run_cv_and_job
    from learning_advisor import build_advisor_section


# =====================================================
# 4. File helpers
# =====================================================

def save_upload_to_temp(uploaded) -> Path:
    suffix = Path(uploaded.name).suffix.lower()

    with tempfile.NamedTemporaryFile(
        delete=False,
        suffix=suffix
    ) as tmp:
        tmp.write(uploaded.getbuffer())
        return Path(tmp.name)


def check_upload(uploaded) -> None:
    """Reject a file that is not what its name says, is damaged, too big or too long."""
    security.validate_upload(
        bytes(uploaded.getbuffer()), uploaded.name, max_bytes=MAX_UPLOAD_BYTES
    )


UPLOAD_ERRORS_AR = {
    "unsupported_file_type": "نوع الملف مش مدعوم. ارفعي PDF أو DOCX أو TXT.",
    "empty_file": "الملف فاضي.",
    "file_too_large": "الملف كبير. الحد الأقصى 10 ميجا.",
    "too_many_pages": "الملف فيه صفحات كتير. الحد الأقصى 15 صفحة.",
    "content_mismatch": "محتوى الملف مش بيطابق امتداده. تأكدي إنه ملف حقيقي.",
    "corrupt_file": "الملف تالف ومقدرناش نفتحه.",
    "encrypted_file": "الملف عليه كلمة سر. ارفعي نسخة من غير كلمة سر.",
}


def read_upload_text(uploaded) -> str:
    tmp_path = save_upload_to_temp(uploaded)

    try:
        return (extract_text(str(tmp_path)) or "").strip()
    finally:
        tmp_path.unlink(missing_ok=True)


def analyze_cv_upload(uploaded) -> dict:
    tmp_path = save_upload_to_temp(uploaded)

    try:
        return analyze_cv(tmp_path)
    finally:
        tmp_path.unlink(missing_ok=True)


def save_submission(result: dict, original_name: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    submission_id = uuid.uuid4().hex

    result["submission_id"] = submission_id
    result["original_file_name"] = original_name
    result["file_name"] = f"{submission_id}{Path(original_name).suffix.lower() or '.pdf'}"
    result["uploaded_at"] = datetime.now().isoformat(
        timespec="seconds"
    )

    output_file = OUTPUT_DIR / f"{submission_id}_analysis.json"

    _write_json_atomic(output_file, result)

    return output_file


# =====================================================
# 5. Pipeline
# =====================================================

def run_pipeline(cv_file, job_file, job_text: str, progress=None) -> dict:

    def step(message: str) -> None:
        if progress is not None:
            progress(message)

    for uploaded in (cv_file, job_file):
        if uploaded is not None:
            try:
                check_upload(uploaded)
            except security.UploadRejected as rejected:
                raise ValueError(UPLOAD_ERRORS_AR.get(rejected.code, rejected.message))

    job_source = security.limit_text(
        read_upload_text(job_file)
        if job_file
        else job_text.strip()
    )

    # The job description does not depend on the CV, so analyse both at once.
    step("1/3 قراءة السيرة الذاتية وتحليل الوظيفة...")
    cv_result, job_data = run_cv_and_job(
        lambda: analyze_cv_upload(cv_file),
        lambda: analyze_job_description(job_source),
        timeout=ANALYSIS_TIMEOUT_SECONDS,
    )

    if not cv_result.get("ai_extracted_info"):
        raise ValueError(
            "فشل استخراج بيانات السيرة الذاتية. جربي تاني."
        )

    saved_path = save_submission(cv_result, cv_file.name)
    security.purge_old_files(OUTPUT_DIR, OUTPUT_RETENTION_DAYS)

    log.info(
        "CV analyzed | file=%s | status=%s | saved=%s",
        security.short_ref(cv_file.name),
        cv_result.get("ai_extraction_status"),
        saved_path.name,
    )

    log.info(
        "Job analyzed | title=%s | career_field=%s | provider=%s",
        job_data.get("job_title"),
        job_data.get("career_field"),
        job_data.get("provider"),
    )

    step("2/3 مقارنة السيرة بالوظيفة...")
    match = match_cv_to_job(cv_result, job_data)

    log.info(
        "Matching done | cv=%s | score=%s | coverage=%s | status=%s",
        security.short_ref(cv_file.name),
        match.get("matching_score"),
        match.get("evaluation_coverage"),
        match.get("status"),
    )

    step("3/3 تجهيز التوصيات...")
    advisor = build_advisor_section(match)

    return {
        "cv": cv_result,
        "job": job_data,
        "match": match,
        "advisor": advisor,
        "saved_path": str(saved_path),
    }


def handle_submit(cv_file, job_file, job_text: str) -> None:

    if cv_file is None:
        st.warning("ارفعي السيرة الذاتية الأول.")
        return

    if job_file is None and not job_text.strip():
        st.warning("ارفعي ملف الوظيفة أو الصقي نصها.")
        return

    st.session_state.pop("analysis", None)
    st.session_state.pop("confirmed_specialty", None)
    st.session_state.pop("show_specialty_picker", None)

    with st.spinner("جاري تحليل السيرة الذاتية والوظيفة...") as _:
        status = st.empty()

        try:
            st.session_state["analysis"] = run_pipeline(
                cv_file,
                job_file,
                job_text,
                progress=status.info,
            )
            status.empty()

        except Exception as error:
            log.exception(
                "Pipeline failed | cv=%s",
                security.short_ref(cv_file.name)
            )

            if isinstance(error, AnalysisTimeout):
                st.error("التحليل أخد وقت أطول من المتوقع (غالبًا الخدمة مشغولة). استني دقيقة وجربي تاني.")
            elif isinstance(error, ValueError):
                st.error(f"تعذّر إجراء التحليل: {error}")
            else:
                st.error("تعذّر إجراء التحليل دلوقتي. جربي تاني بعد شوية، ولو اتكررت راجعي الـ log.")


# =====================================================
# 6. Display helpers
# =====================================================

def show_cv_details(result: dict) -> None:

    if result.get("ai_extraction_status") == "success":
        st.success("تم الاستخراج بنجاح")
    else:
        st.warning(
            "فشل الاستخراج بالذكاء الاصطناعي: "
            f"{result.get('ai_extraction_error')}"
        )

    ai = result["ai_extracted_info"]

    if ai.get("professional_summary"):
        st.write(ai["professional_summary"])

    tab_exp, tab_edu, tab_proj, tab_skills, tab_cert = st.tabs(
        [
            "الخبرة",
            "التعليم",
            "المشاريع",
            "المهارات",
            "الشهادات",
        ]
    )

    with tab_exp:

        if not ai.get("experience"):
            st.write("لا توجد خبرات.")

        for job in ai.get("experience", []):
            st.markdown(
                f"**{job.get('title') or '—'}** — "
                f"{job.get('company') or '—'}"
            )

            st.caption(job.get("dates") or "")

            for line in job.get("description", []):
                st.markdown(f"- {line}")

    with tab_edu:

        for edu in ai.get("education", []):
            st.markdown(f"**{edu.get('degree') or '—'}**")
            st.write(edu.get("institution") or "")

            st.caption(
                " | ".join(
                    x for x in [
                        edu.get("dates"),
                        edu.get("grade"),
                    ]
                    if x
                )
            )

    with tab_proj:

        for project in ai.get("projects", []):
            st.markdown(
                f"**{project.get('name') or '—'}**"
            )

            for line in project.get("description", []):
                st.markdown(f"- {line}")

            st.write("")

    with tab_skills:

        st.markdown("**المهارات التقنية**")
        st.write(" • ".join(ai.get("skills", [])) or "—")

        st.markdown("**المهارات الشخصية**")
        st.write(" • ".join(ai.get("soft_skills", [])) or "—")

        st.markdown("**اللغات**")
        st.write(" • ".join(ai.get("languages", [])) or "—")

        added = ai.get("added_from_text") or {}
        added_names = (
            list(added.get("skills", []))
            + list(added.get("soft_skills", []))
            + list(added.get("certifications", []))
        )
        if added_names:
            st.caption("أضافها فحص النص ومكانتش في الاستخراج الأول: " + " • ".join(added_names))

    with tab_cert:

        if not ai.get("certifications"):
            st.write("لا توجد شهادات.")

        for cert in ai.get("certifications", []):
            st.markdown(
                f"**{cert.get('name') or '—'}**"
            )

            st.caption(
                " | ".join(
                    x for x in [
                        cert.get("issuer"),
                        cert.get("date"),
                    ]
                    if x
                )
            )


def render_cv_summary(cv_result: dict) -> None:

    ai = cv_result["ai_extracted_info"]

    with st.container(border=True):
        st.markdown(
            ui.candidate_html(
                ai.get("candidate_name"),
                ai.get("suggested_specialty"),
                cv_result.get("contact_info") or {},
            ),
            unsafe_allow_html=True,
        )

        with st.expander("تفاصيل السيرة الذاتية"):
            show_cv_details(cv_result)


def save_specialty(
    analysis: dict,
    suggested: str,
    confirmed: str
) -> None:

    cv_result = analysis["cv"]

    cv_result["suggested_specialty"] = suggested
    cv_result["confirmed_specialty"] = confirmed

    _write_json_atomic(
        Path(analysis["saved_path"]),
        cv_result
    )

    st.session_state["confirmed_specialty"] = confirmed

    log.info(
        "Specialty confirmed | file=%s | suggested=%s | confirmed=%s | corrected=%s",
        security.short_ref(cv_result.get("original_file_name")),
        suggested,
        confirmed,
        confirmed != suggested,
    )


def render_specialty_confirmation(analysis: dict) -> None:

    suggested = (
        analysis["cv"]["ai_extracted_info"].get(
            "suggested_specialty"
        )
        or "غير محدد"
    )

    confirmed = st.session_state.get("confirmed_specialty")

    st.markdown(ui.section_html("تأكيد التخصص"), unsafe_allow_html=True)

    if confirmed:

        st.success(f"التخصص المؤكد: {confirmed}")

        if confirmed != suggested:
            st.info(
                "ارفعي وصف وظيفة من تخصصك واضغطي "
                "'حلل وقارن' عشان نقيّم السيرة الذاتية عليها."
            )

        return

    st.write(
        f"النظام شايف إن تخصصك **{suggested}**. هو ده صح؟"
    )

    col_yes, col_no = st.columns(2)

    if col_yes.button("أيوه، ده تخصصي"):
        save_specialty(analysis, suggested, suggested)
        st.rerun()

    if col_no.button("لأ، تخصصي مختلف"):
        st.session_state["show_specialty_picker"] = True

    if st.session_state.get("show_specialty_picker"):

        choice = st.selectbox(
            "اختاري تخصصك الصح",
            SPECIALTIES,
            key="specialty_choice"
        )

        if st.button("احفظ التخصص"):
            save_specialty(analysis, suggested, choice)
            st.rerun()


# =====================================================
# 7. Matching Results
# =====================================================

def render_match(
    match: dict,
    job: dict,
    advisor: dict
) -> None:

    score = match.get(
        "matching_score",
        match.get("overall_score", 0)
    )

    score_value = float(score) if score is not None else 0.0

    status = match.get("status", "")

    if status == "Accepted for Interview":
        status_label = "مناسب للمقابلة"

    elif status == "Potentially Suitable":
        status_label = "مناسب مبدئيًا"

    elif status == "Needs Review":
        status_label = "يحتاج مراجعة"

    elif status == "Rejected":
        status_label = "غير مناسب حاليًا"

    elif status == "Not Accepted (Seniority / Skill Gap)":
        status_label = "يحتاج تطوير بسبب فجوة الخبرة أو المهارات"

    else:
        status_label = status or "غير محدد"

    breakdown = match.get("breakdown") or {}
    skills_result = breakdown.get("skills") or {}
    resp_result = breakdown.get("responsibilities") or {}

    st.markdown(
        ui.section_html("نتيجة المطابقة"),
        unsafe_allow_html=True,
    )

    gate_open = float((match.get("relevance") or {}).get("gate", 1.0)) >= 1.0
    overview_note = (
        "النسبة النهائية مجموع أربع درجات فرعية بأوزان مختلفة، "
        "كل واحدة موضحة تحت عشان تعرفي القوة والضعف فين."
        if gate_open
        else "النسبة النهائية مجموع أربع درجات فرعية بأوزان مختلفة، "
        "ومعاها معامل ملاءمة بيقلّل وزن الخبرة والتعليم لأن السيرة بعيدة عن الوظيفة "
        "(الشرح بالأرقام تحت الدرجات)."
    )

    st.markdown(
        ui.overview_html(
            score_value,
            job.get("job_title"),
            status_label,
            overview_note,
        ),
        unsafe_allow_html=True,
    )

    if match.get("seniority_warning"):
        st.markdown(
            ui.alert_html(match["seniority_warning"]),
            unsafe_allow_html=True,
        )

    st.markdown(
        ui.section_html("الدرجات التفصيلية", "كل درجة بوزنها في النتيجة"),
        unsafe_allow_html=True,
    )
    st.markdown(ui.subscores_html(match), unsafe_allow_html=True)

    st.markdown(
        ui.section_html("مطابقة المهارات المطلوبة"),
        unsafe_allow_html=True,
    )
    skill_groups = (
        skills_result.get("matched_required_skills", []),
        skills_result.get("review_required_skills", []),
        skills_result.get("missing_required_skills", []),
    )
    summary_line = ui.skills_summary(*skill_groups)
    if summary_line:
        st.caption(summary_line)
    st.markdown(ui.skills_html(*skill_groups), unsafe_allow_html=True)

    resp_rows = ui.responsibilities_html(resp_result)

    if resp_rows:
        resp_summary = ui.responsibilities_summary(resp_result)
        with st.expander(
            "تفاصيل مطابقة المسؤوليات"
            + (f" ({resp_summary})" if resp_summary else "")
        ):
            st.caption(ui.RESPONSIBILITIES_NOTE)
            st.markdown(resp_rows, unsafe_allow_html=True)

    st.markdown(
        ui.section_html("الخطوة الجاية", "مصادر تقفل الفجوة"),
        unsafe_allow_html=True,
    )

    if not advisor:
        st.info("لا توجد توصيات متاحة حاليًا.")
        return

    if advisor.get("type") == "encouragement":
        st.markdown(
            f'<div class="cl-success">{html.escape(advisor.get("message", "أداء جيد!"))}</div>',
            unsafe_allow_html=True,
        )
        return

    links = advisor.get("links") or []

    if not links:
        st.info("لا توجد مصادر متاحة حاليًا.")
        return

    for item in links:
        st.markdown(
            ui.resource_html(
                item.get("skill"),
                item.get("explanation"),
                item.get("name"),
                item.get("url"),
            ),
            unsafe_allow_html=True,
        )

    roadmap = advisor.get("roadmap") or {}
    steps = roadmap.get("steps") or []
    if steps:
        with st.expander("خطة التعلم المقترحة (تقدير تقريبي)"):
            for step in steps:
                pre = ", ".join(step.get("prerequisites") or []) or "-"
                st.markdown(
                    f"**{step['order']}. {html.escape(step['skill'])}** "
                    f"({step['priority']}, {step['resource_level']}, ~{step['estimated_hours']}h)  \n"
                    f"Project: {html.escape(step['project'])}  \n"
                    f"Learn first: {html.escape(pre)}"
                )
            st.caption(f"~{roadmap['required_hours']}h for the required skills. {roadmap['note']}")


# =====================================================
# 8. Page
# =====================================================

st.markdown(ui.hero_html(), unsafe_allow_html=True)

col_cv, col_job = st.columns(2, gap="medium")

with col_cv:
    with st.container(border=True):
        st.markdown(
            ui.card_title_html(
                "1", "السيرة الذاتية", "PDF أو DOCX أو TXT"
            ),
            unsafe_allow_html=True,
        )

        cv_file = st.file_uploader(
            "ارفعي ملف السيرة الذاتية",
            type=UPLOAD_TYPES,
            key="cv_upload",
            label_visibility="collapsed",
        )

with col_job:
    with st.container(border=True):
        st.markdown(
            ui.card_title_html(
                "2", "الوظيفة", "ارفعي ملف أو الصقي النص"
            ),
            unsafe_allow_html=True,
        )

        job_file = st.file_uploader(
            "ارفعي ملف الوظيفة (اختياري)",
            type=UPLOAD_TYPES,
            key="job_upload",
            label_visibility="collapsed",
        )

        job_text = st.text_area(
            "أو الصقي نص الوظيفة هنا",
            height=120,
            key="job_text",
            placeholder="أو الصقي نص الوصف الوظيفي هنا...",
            label_visibility="collapsed",
        )

        st.caption("لو رفعتي ملف للوظيفة، هيتاخد بدل النص.")

st.caption(
    f"الخصوصية: السيرة بتتبعت لخدمة ذكاء اصطناعي خارجية للتحليل، ونتيجة التحليل بتتحفظ على السيرفر "
    f"وبتتمسح تلقائيًا بعد {OUTPUT_RETENTION_DAYS:g} أيام."
)

if st.button("حلل وقارن", type="primary", use_container_width=True):
    handle_submit(
        cv_file,
        job_file,
        job_text
    )

analysis = st.session_state.get("analysis")

if analysis:

    st.write("")

    render_cv_summary(analysis["cv"])

    st.write("")

    render_specialty_confirmation(analysis)

    st.write("")

    render_match(
        analysis["match"],
        analysis["job"],
        analysis["advisor"]
    )
