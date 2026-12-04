"""Visual layer for the CareerLens Streamlit app (styles + HTML builders)."""
from __future__ import annotations

import html
from typing import Iterable

FONT_IMPORT = (
    "@import url('https://fonts.googleapis.com/css2?"
    "family=Cairo:wght@400;600;700;800&display=swap');"
)

CSS = FONT_IMPORT + """
:root {
  --cl-ink: #0f172a;
  --cl-muted: #475569;
  --cl-line: #d8e0ea;
  --cl-bg: #f3f6fa;
  --cl-card: #ffffff;
  --cl-soft: #f1f5f9;
  --cl-field: #ffffff;
  --cl-dash: #94a3b8;
  --cl-brand: #0f766e;
  --cl-brand-2: #164e63;
  --cl-on-brand: #ffffff;
  --cl-ring-track: #e2e8f0;
  --cl-shadow: rgba(15,23,42,.22);
  --cl-ok: #15803d;
  --cl-ok-bg: #dcfce7;
  --cl-ok-ink: #14532d;
  --cl-warn: #b45309;
  --cl-warn-bg: #fef3c7;
  --cl-warn-ink: #78350f;
  --cl-bad: #b91c1c;
  --cl-bad-bg: #fee2e2;
  --cl-bad-ink: #7f1d1d;
  --cl-info-bg: #e0f2fe;
  --cl-info-ink: #0c4a6e;
  --cl-mid: #0f766e;
  --cl-mid-bg: #ccfbf1;
  --cl-mid-ink: #134e4a;
}
@media (prefers-color-scheme: dark) {
  :root {
    --cl-ink: #e8eef6;
    --cl-muted: #aab6c8;
    --cl-line: #2c3b55;
    --cl-bg: #0b1220;
    --cl-card: #131d31;
    --cl-soft: #1b2740;
    --cl-field: #0f1830;
    --cl-dash: #55678a;
    --cl-brand: #2dd4bf;
    --cl-brand-2: #38bdf8;
    --cl-on-brand: #04201d;
    --cl-ring-track: #26344f;
    --cl-shadow: rgba(0,0,0,.55);
    --cl-ok: #4ade80;
    --cl-ok-bg: #12331f;
    --cl-ok-ink: #bbf7d0;
    --cl-warn: #fbbf24;
    --cl-warn-bg: #3a2c0c;
    --cl-warn-ink: #fde68a;
    --cl-bad: #f87171;
    --cl-bad-bg: #3b1417;
    --cl-bad-ink: #fecaca;
    --cl-info-bg: #0c2a3f;
    --cl-info-ink: #bae6fd;
    --cl-mid: #2dd4bf;
    --cl-mid-bg: #0e3330;
    --cl-mid-ink: #99f6e4;
  }
}
html, body, .stApp, .stApp * { font-family: 'Cairo', 'Segoe UI', Tahoma, sans-serif; }
html, body { color-scheme: light dark; }
.stApp { direction: rtl; background: var(--cl-bg); color: var(--cl-ink); }
.stApp [data-testid="stIconMaterial"], .stApp .material-icons,
.stApp [class*="material-symbols"] { font-family: 'Material Symbols Rounded', 'Material Icons' !important; }
#MainMenu, footer, [data-testid="stToolbar"] { visibility: hidden; }
[data-testid="stHeader"] { background: transparent; }
.block-container { max-width: 1040px; padding-top: 1.5rem; padding-bottom: 4rem; }
.stApp h1, .stApp h2, .stApp h3, .stApp p, .stApp label, .stApp li { text-align: right; }
[data-testid="stHeading"] a, .stMarkdown a.anchor-link, [data-testid="stHeaderActionElements"] { display: none !important; }

/* hero */
.cl-hero {
  background: linear-gradient(135deg, #0f766e 0%, #164e63 100%);
  color: #fff; border-radius: 24px; padding: 34px 36px; margin-bottom: 22px;
  position: relative; overflow: hidden; box-shadow: 0 18px 40px -22px var(--cl-shadow);
}
.cl-hero::after {
  content: ''; position: absolute; left: -60px; top: -60px; width: 240px; height: 240px;
  border-radius: 50%; background: rgba(255,255,255,.08);
}
.cl-hero-top { display: flex; align-items: center; gap: 14px; }
.cl-logo {
  width: 52px; height: 52px; border-radius: 16px; background: rgba(255,255,255,.18);
  display: flex; align-items: center; justify-content: center; font-size: 26px;
}
.cl-hero h1 { color: #fff; margin: 0; font-size: 2.2rem; font-weight: 800; letter-spacing: .2px; padding: 0; }
.cl-hero p { color: #e0f2fe; margin: 12px 0 0; font-size: 1.05rem; line-height: 1.8; max-width: 640px; }
.cl-steps { display: flex; gap: 10px; margin-top: 20px; flex-wrap: wrap; position: relative; z-index: 1; }
.cl-step {
  background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.22);
  border-radius: 999px; padding: 6px 16px; font-size: .92rem; font-weight: 600;
}
.cl-step b { background: #fff; color: #164e63; border-radius: 50%;
  width: 22px; height: 22px; display: inline-flex; align-items: center; justify-content: center;
  margin-left: 8px; font-size: .8rem; }

/* generic cards */
.cl-card-title { display: flex; align-items: center; gap: 10px; font-weight: 800; font-size: 1.15rem; margin: 0 0 4px; }
.cl-card-title .cl-num { background: #0f766e; color: #fff; width: 28px; height: 28px; border-radius: 9px;
  display: inline-flex; align-items: center; justify-content: center; font-size: .9rem; }
.cl-card-sub { color: var(--cl-muted); font-size: .9rem; margin-bottom: 8px; }
[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--cl-card); border-radius: 20px !important; border: 1px solid var(--cl-line) !important;
  box-shadow: 0 6px 24px -14px var(--cl-shadow);
}
[data-testid="stFileUploaderDropzone"] { border: 2px dashed var(--cl-dash); border-radius: 14px; background: var(--cl-soft); }
[data-testid="stFileUploaderDropzone"]:hover { border-color: var(--cl-brand); background: var(--cl-mid-bg); }
.stTextArea textarea { border-radius: 14px; direction: rtl; background: var(--cl-field) !important; color: var(--cl-ink) !important; -webkit-text-fill-color: var(--cl-ink); border: 1px solid var(--cl-line); }
.stTextArea textarea::placeholder { color: var(--cl-muted) !important; -webkit-text-fill-color: var(--cl-muted); }
.stTextInput input { background: var(--cl-field) !important; color: var(--cl-ink) !important; -webkit-text-fill-color: var(--cl-ink); }
[data-testid="stFileUploaderFileName"] { color: var(--cl-ink) !important; }
[data-testid="stFileUploaderDropzone"] button { background: var(--cl-card); color: var(--cl-ink); border: 1px solid var(--cl-line); }
.stButton > button { border-radius: 14px; font-weight: 700; padding: .6rem 1.4rem; border: 1px solid var(--cl-line); }
.stButton > button[kind="primary"] {
  background: linear-gradient(135deg, #0f766e, #164e63); border: none; color: #fff;
  font-size: 1.1rem; padding: .85rem 1rem; box-shadow: 0 10px 24px -10px rgba(30,58,138,.7);
}
.stButton > button[kind="primary"]:hover { filter: brightness(1.08); }
[data-testid="stExpander"] { border-radius: 16px; border: 1px solid var(--cl-line); background: var(--cl-card); }
.stTabs [data-baseweb="tab"] { font-weight: 700; }
.stApp, .stApp p, .stApp span, .stApp label, .stApp li, .stApp div[data-testid="stMarkdownContainer"] { color: var(--cl-ink); }
.stApp [data-testid="stCaptionContainer"] { color: var(--cl-muted); }
.stApp [data-testid="stFileUploaderDropzone"] small, .stApp [data-testid="stFileUploaderDropzoneInstructions"] * { color: var(--cl-muted) !important; }
.stApp [data-testid="stFileUploaderFile"], .stApp [data-testid="stFileUploaderFileName"] { color: var(--cl-ink) !important; }
.stApp .stButton > button:not([kind="primary"]) { background: var(--cl-card); color: var(--cl-ink); }
.stApp a { color: var(--cl-brand); }
.stApp .cl-res a, .stApp .cl-res a:hover { color: #fff !important; }
[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .cl-card-title) {
  background: var(--cl-card) !important; border: 1px solid var(--cl-line) !important; border-radius: 20px !important;
  padding: 1rem 1.1rem; box-shadow: 0 6px 24px -14px var(--cl-shadow); }
[data-testid="stTextAreaRootElement"] { background: var(--cl-field) !important; border: 1px solid var(--cl-line) !important; border-radius: 14px; }
.stApp [data-baseweb="textarea"], .stApp [data-baseweb="base-input"], .stApp .stTextArea > div > div {
  background: var(--cl-field) !important; border-color: var(--cl-line) !important; border-radius: 14px; }
.stApp [data-baseweb="textarea"]:focus-within { border-color: var(--cl-brand) !important; }
.stApp [data-testid="stExpander"] summary, .stApp [data-testid="stExpander"] details { background: var(--cl-card); color: var(--cl-ink); }
:focus-visible { outline: 3px solid var(--cl-brand); outline-offset: 2px; }
.stButton > button, [data-testid="stFileUploaderDropzone"] button { min-height: 44px; }

/* section heading */
.cl-section { display: flex; align-items: center; gap: 10px; margin: 34px 0 14px; }
.cl-section h2 { margin: 0; padding: 0; font-size: 1.5rem; font-weight: 800; }
.cl-section::before { content: ''; width: 6px; height: 28px; border-radius: 6px;
  background: linear-gradient(180deg, #0f766e, #164e63); }
.cl-section small { color: var(--cl-muted); font-size: .9rem; font-weight: 400; margin-right: auto; }

/* candidate */
.cl-cand { display: flex; align-items: center; gap: 16px; }
.cl-avatar { width: 58px; height: 58px; border-radius: 18px; flex: none;
  background: linear-gradient(135deg, #0f766e, #164e63); color: #fff;
  display: flex; align-items: center; justify-content: center; font-size: 1.5rem; font-weight: 800; }
.cl-cand h3 { margin: 0; padding: 0; font-size: 1.35rem; font-weight: 800; }
.cl-badge { display: inline-block; background: var(--cl-info-bg); color: var(--cl-info-ink); border-radius: 999px;
  padding: 3px 12px; font-size: .85rem; font-weight: 700; margin-top: 4px; }
.cl-contacts { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }
.cl-contact { background: var(--cl-soft); border-radius: 12px; padding: 6px 12px; font-size: .88rem; color: var(--cl-ink); }
.cl-contact.off { opacity: .5; }
.cl-contact bdi { direction: ltr; unicode-bidi: isolate; }

/* score overview */
.cl-overview { display: flex; gap: 28px; align-items: center; background: var(--cl-card); border: 1px solid var(--cl-line);
  border-radius: 24px; padding: 28px 32px; box-shadow: 0 10px 30px -16px var(--cl-shadow); }
.cl-ring { --p: 0; --c: var(--cl-ok); width: 168px; height: 168px; border-radius: 50%; flex: none;
  background: conic-gradient(var(--c) calc(var(--p) * 1%), var(--cl-ring-track) 0);
  display: flex; align-items: center; justify-content: center; }
.cl-ring-in { width: 130px; height: 130px; border-radius: 50%; background: var(--cl-card); display: flex;
  flex-direction: column; align-items: center; justify-content: center; }
.cl-ring-in b { font-size: 2.4rem; font-weight: 800; line-height: 1; color: var(--c); direction: ltr; }
.cl-ring-in span { font-size: .8rem; color: var(--cl-muted); margin-top: 4px; }
.cl-ov-body { flex: 1; min-width: 0; }
.cl-ov-job { color: var(--cl-muted); font-size: .95rem; }
.cl-ov-job strong { color: var(--cl-ink); }
.cl-status { display: inline-block; border-radius: 12px; padding: 6px 16px; font-weight: 800; font-size: 1.1rem; margin: 8px 0; }
.cl-ov-note { color: var(--cl-muted); font-size: .9rem; line-height: 1.8; }
.cl-tone-ok { --c: var(--cl-ok); } .cl-tone-ok.cl-status { background: var(--cl-ok-bg); color: var(--cl-ok-ink); }
.cl-tone-mid { --c: var(--cl-mid); } .cl-tone-mid.cl-status { background: var(--cl-mid-bg); color: var(--cl-mid-ink); }
.cl-tone-warn { --c: var(--cl-warn); } .cl-tone-warn.cl-status { background: var(--cl-warn-bg); color: var(--cl-warn-ink); }
.cl-tone-bad { --c: var(--cl-bad); } .cl-tone-bad.cl-status { background: var(--cl-bad-bg); color: var(--cl-bad-ink); }

.cl-alert { display: flex; gap: 12px; align-items: flex-start; background: var(--cl-warn-bg); color: var(--cl-warn-ink);
  border: 1px solid var(--cl-warn); border-radius: 16px; padding: 14px 18px; margin-top: 14px; line-height: 1.8; }
.cl-alert .ic { font-size: 1.3rem; }
.cl-alert bdi { direction: ltr; unicode-bidi: isolate; }

/* sub scores */
.cl-subgrid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
.cl-sub { background: var(--cl-card); border: 1px solid var(--cl-line); border-radius: 18px; padding: 18px;
  box-shadow: 0 6px 20px -14px var(--cl-shadow); border-top: 5px solid var(--c, var(--cl-ok)); }
.cl-sub-head { display: flex; justify-content: space-between; align-items: baseline; }
.cl-sub-name { font-weight: 800; font-size: 1rem; }
.cl-sub-w { font-size: .78rem; color: var(--cl-muted); background: var(--cl-soft); border-radius: 999px; padding: 2px 9px; }
.cl-sub-val { font-size: 2rem; font-weight: 800; color: var(--c); margin: 6px 0 8px; direction: ltr; text-align: right; }
.cl-bar { height: 9px; background: var(--cl-ring-track); border-radius: 999px; overflow: hidden; direction: ltr; }
.cl-bar > i { display: block; height: 100%; border-radius: 999px; background: var(--c, var(--cl-ok)); }
.cl-sub-detail { margin-top: 10px; font-size: .8rem; color: var(--cl-muted); line-height: 1.6; }
.cl-sub-na { font-size: .75rem; color: var(--cl-muted); }
.cl-gate { margin-top: 14px; background: var(--cl-soft); border: 1px solid var(--cl-line); border-radius: 16px;
  padding: 14px 18px; font-size: .86rem; line-height: 1.9; color: var(--cl-muted); }
.cl-gate b { color: var(--cl-ink); display: block; margin-bottom: 4px; }
.cl-gate code { direction: ltr; unicode-bidi: isolate; font-size: .82rem; }

/* skills */
.cl-skillgrid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
.cl-skillcol { background: var(--cl-card); border: 1px solid var(--cl-line); border-radius: 18px; padding: 16px 18px; min-height: 120px; }
.cl-skillcol h4 { margin: 0 0 12px; font-size: 1rem; font-weight: 800; display: flex; align-items: center; gap: 8px; }
.cl-count { font-size: .8rem; border-radius: 999px; padding: 1px 10px; font-weight: 800; }
.cl-chip { display: inline-block; padding: 5px 13px; margin: 4px; border-radius: 999px; font-size: .88rem; font-weight: 600;
  background: var(--cl-info-bg); color: var(--cl-info-ink); direction: ltr; unicode-bidi: isolate; }
.cl-chip-ok { background: var(--cl-ok-bg); color: var(--cl-ok-ink); }
.cl-chip-review { background: var(--cl-warn-bg); color: var(--cl-warn-ink); }
.cl-chip-missing { background: var(--cl-bad-bg); color: var(--cl-bad-ink); }
.cl-skillcol.ok { border-top: 5px solid var(--cl-ok); }
.cl-skillcol.review { border-top: 5px solid var(--cl-warn); }
.cl-skillcol.missing { border-top: 5px solid var(--cl-bad); }
.cl-skillcol.ok .cl-count { background: var(--cl-ok-bg); color: var(--cl-ok-ink); }
.cl-skillcol.review .cl-count { background: var(--cl-warn-bg); color: var(--cl-warn-ink); }
.cl-skillcol.missing .cl-count { background: var(--cl-bad-bg); color: var(--cl-bad-ink); }
.cl-empty { color: var(--cl-muted); font-size: .9rem; }

/* responsibilities */
.cl-resp { display: flex; align-items: center; gap: 12px; padding: 10px 0; border-bottom: 1px dashed var(--cl-line); }
.cl-resp:last-child { border-bottom: none; }
.cl-resp-t { flex: 1; font-size: .92rem; line-height: 1.7; direction: auto; text-align: start; }
.cl-resp-s { font-weight: 800; font-size: .85rem; border-radius: 999px; padding: 2px 10px; direction: ltr; }
.cl-resp-s.ok { background: var(--cl-ok-bg); color: var(--cl-ok-ink); }
.cl-resp-s.no { background: var(--cl-bad-bg); color: var(--cl-bad-ink); }

/* resources */
.cl-res { background: var(--cl-card); border: 1px solid var(--cl-line); border-radius: 18px; padding: 16px 20px; margin-bottom: 12px;
  display: flex; justify-content: space-between; gap: 16px; align-items: center; }
.cl-res h4 { margin: 0 0 4px; font-size: 1.02rem; font-weight: 800; }
.cl-res p { margin: 0; color: var(--cl-muted); font-size: .88rem; line-height: 1.7; }
.cl-res a { white-space: nowrap; text-decoration: none; background: linear-gradient(135deg, #0f766e, #164e63);
  color: #fff !important; padding: 8px 18px; border-radius: 12px; font-weight: 700; font-size: .9rem; }
.cl-success { background: var(--cl-ok-bg); color: var(--cl-ok-ink); border-radius: 16px; padding: 16px 20px; font-weight: 700; }

@media (max-width: 820px) {
  .cl-subgrid { grid-template-columns: repeat(2, 1fr); }
  .cl-skillgrid { grid-template-columns: 1fr; }
  .cl-overview { flex-direction: column; text-align: center; padding: 22px 18px; }
  .cl-res { flex-direction: column; align-items: stretch; }
  .cl-hero { padding: 22px 18px; border-radius: 20px; }
}
@media (max-width: 520px) {
  .block-container { padding-left: 1rem; padding-right: 1rem; padding-top: 1rem; }
  .cl-hero h1 { font-size: 1.8rem; }
  .cl-hero p { font-size: .98rem; }
  .cl-steps { gap: 8px; }
  .cl-step { padding: 5px 12px; font-size: .85rem; }
  .cl-section { margin: 26px 0 12px; }
  .cl-section h2 { font-size: 1.3rem; }
  .cl-sub { padding: 14px; }
  .cl-sub-val { font-size: 1.7rem; }
  .cl-ring { width: 144px; height: 144px; }
  .cl-ring-in { width: 110px; height: 110px; }
  .cl-cand { align-items: flex-start; }
}
"""

SUB_SCORE_META = [
    ("skills", "المهارات", 45),
    ("responsibilities", "المسؤوليات", 25),
    ("experience", "سنوات الخبرة", 20),
    ("education", "التعليم", 10),
]


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""))


def tone(score: float) -> str:
    if score >= 75:
        return "ok"
    if score >= 60:
        return "mid"
    if score >= 40:
        return "warn"
    return "bad"


def one_line(markup: str) -> str:
    """Strip indentation/blank lines so markdown never treats HTML as code."""
    return " ".join(line.strip() for line in markup.splitlines() if line.strip())


def hero_html() -> str:
    return one_line(
        """
        <div class="cl-hero">
          <div class="cl-hero-top"><div class="cl-logo">🔍</div><h1>CareerLens</h1></div>
          <p>ارفعي السيرة الذاتية والوظيفة، واعرفي نسبة التقارب بالتفصيل
          مع الخطوات اللي تقفل الفجوة.</p>
          <div class="cl-steps">
            <span class="cl-step"><b>1</b>السيرة الذاتية</span>
            <span class="cl-step"><b>2</b>الوظيفة</span>
            <span class="cl-step"><b>3</b>النتيجة والتوصيات</span>
          </div>
        </div>
        """
    )


def card_title_html(num: str, title: str, sub: str = "") -> str:
    return one_line(
        f'<div class="cl-card-title"><span class="cl-num">{esc(num)}</span>{esc(title)}</div>'
        f'<div class="cl-card-sub">{esc(sub)}</div>'
    )


def section_html(title: str, hint: str = "") -> str:
    small = f"<small>{esc(hint)}</small>" if hint else ""
    return f'<div class="cl-section"><h2>{esc(title)}</h2>{small}</div>'


def candidate_html(name: str, specialty: str, contact: dict) -> str:
    initial = (name or "?").strip()[:1] or "?"

    def pill(label, value):
        if value:
            return f'<span class="cl-contact"><b>{esc(label)}</b> · <bdi>{esc(value)}</bdi></span>'
        return f'<span class="cl-contact off"><b>{esc(label)}</b> · —</span>'

    def flag(label, value):
        return pill(label, "✓ موجود" if value else "")

    return one_line(
        f"""
        <div class="cl-cand">
          <div class="cl-avatar">{esc(initial)}</div>
          <div>
            <h3>{esc(name or '—')}</h3>
            <span class="cl-badge">التخصص المقترح: {esc(specialty or '—')}</span>
          </div>
        </div>
        <div class="cl-contacts">
          {pill('Email', contact.get('email'))}
          {pill('Phone', contact.get('phone'))}
          {flag('LinkedIn', contact.get('linkedin'))}
          {flag('GitHub', contact.get('github'))}
        </div>
        """
    )


def overview_html(score: float, job_title: str, status_label: str, note: str) -> str:
    t = tone(score)
    return one_line(
        f"""
        <div class="cl-overview">
          <div class="cl-ring cl-tone-{t}" style="--p:{score:.1f}">
            <div class="cl-ring-in cl-tone-{t}"><b>{score:.0f}%</b><span>نسبة التقارب</span></div>
          </div>
          <div class="cl-ov-body">
            <div class="cl-ov-job">الوظيفة: <strong>{esc(job_title or '—')}</strong></div>
            <div class="cl-status cl-tone-{t}">{esc(status_label)}</div>
            <div class="cl-ov-note">{esc(note)}</div>
          </div>
        </div>
        """
    )


def alert_html(text: str) -> str:
    return one_line(
        f'<div class="cl-alert"><span class="ic">⚠️</span><div><bdi>{esc(text)}</bdi></div></div>'
    )


def _sub_detail(key: str, block: dict) -> str:
    if key == "experience":
        cand, req = block.get("candidate_years"), block.get("required_years")
        if cand is not None and req is not None and float(req) == 0:
            return "الوظيفة مش بتشترط حد أدنى من سنوات الخبرة"
        if cand is not None and req is not None:
            return f"عندك {cand:g} سنة من أصل {req:g} مطلوبة"
    return block.get("details") or ""


def subscores_html(match: dict) -> str:
    scores = match.get("sub_scores") or {}
    breakdown = match.get("breakdown") or {}
    cards = []
    for key, label, weight in SUB_SCORE_META:
        if key not in scores:
            continue
        value = max(0.0, min(100.0, float(scores[key] or 0)))
        detail = _sub_detail(key, breakdown.get(key) or {})
        cards.append(
            f"""
            <div class="cl-sub cl-tone-{tone(value)}">
              <div class="cl-sub-head"><span class="cl-sub-name">{esc(label)}</span>
              <span class="cl-sub-w">الوزن {weight}%</span></div>
              <div class="cl-sub-val">{value:.0f}%</div>
              <div class="cl-bar"><i style="width:{value:.0f}%"></i></div>
              <div class="cl-sub-detail" dir="auto">{esc(detail)}</div>
            </div>
            """
        )
    return one_line(f'<div class="cl-subgrid">{"".join(cards)}</div>' + gate_note_html(match))


def gate_note_html(match: dict) -> str:
    """Explain, with the numbers, why the total is lower than the weighted sub-scores.

    Experience and education only count in proportion to how relevant the CV is
    to the job (matching_engine.relevance_gate). When that gate is open the four
    sub-scores do add up to the total, so nothing is shown.
    """
    relevance = (match or {}).get("relevance") or {}
    gate = relevance.get("gate")
    score = relevance.get("score")
    if gate is None or score is None:
        return ""
    gate_value = float(gate)
    if gate_value >= 1.0:
        return ""
    return one_line(
        f"""
        <div class="cl-gate">
          <b>ليه النسبة النهائية أقل من مجموع الدرجات الأربع؟</b>
          درجة الخبرة والتعليم بتتضرب في معامل ملاءمة، والملاءمة هي متوسط درجة المهارات
          والمسؤوليات بأوزانهم، وهنا {float(score):.1f}% وهي أقل من 50%.
          المعامل = (الملاءمة ÷ 50)² = <code>{gate_value:.3f}</code>، يعني المحورين
          دول بيدخلوا بـ {gate_value * 100:.1f}% من وزنهم.
          باقي الدرجات (المهارات والمسؤوليات) بتتحسب كاملة.
        </div>
        """
    )


def _chips(items: Iterable, css: str) -> str:
    items = list(items or [])
    if not items:
        return '<span class="cl-empty">لا يوجد</span>'
    return "".join(f'<span class="cl-chip {css}">{esc(i)}</span>' for i in items)


def skills_html(matched, review, missing) -> str:
    def col(kind, title, icon, items, css):
        return (
            f'<div class="cl-skillcol {kind}"><h4>{esc(title)}'
            f'<span class="cl-count">{len(items or [])}</span></h4>{_chips(items, css)}</div>'
        )

    return one_line(
        '<div class="cl-skillgrid">'
        + col("ok", "مهارات متطابقة", "", matched, "cl-chip-ok")
        + col("review", "مهارات تحتاج مراجعة", "", review, "cl-chip-review")
        + col("missing", "مهارات ناقصة", "", missing, "cl-chip-missing")
        + "</div>"
    )


def responsibilities_html(block: dict) -> str:
    rows = []
    for item in block.get("matched_responsibilities") or []:
        text = item.get("responsibility") if isinstance(item, dict) else item
        sim = item.get("similarity") if isinstance(item, dict) else None
        pct = f"{float(sim) * 100:.0f}%" if sim is not None and float(sim) <= 1 else (f"{float(sim):.0f}%" if sim is not None else "✓")
        rows.append(f'<div class="cl-resp"><span class="cl-resp-s ok">{esc(pct)}</span><span class="cl-resp-t">{esc(text)}</span></div>')
    for item in block.get("missing_responsibilities") or []:
        text = item.get("responsibility") if isinstance(item, dict) else item
        sim = item.get("similarity") if isinstance(item, dict) else None
        if sim is not None:
            pct = f"{float(sim) * 100:.0f}%" if float(sim) <= 1 else f"{float(sim):.0f}%"
            badge = f"غير مغطّاة · {pct}"
        else:
            badge = "غير مغطّاة"
        rows.append(f'<div class="cl-resp"><span class="cl-resp-s no">{esc(badge)}</span><span class="cl-resp-t">{esc(text)}</span></div>')
    return one_line("".join(rows)) if rows else ""


def resource_html(skill: str, explanation: str, name: str, url: str) -> str:
    link = f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(name or "افتحي المصدر")} ↗</a>' if url else ""
    return one_line(
        f'<div class="cl-res"><div><h4>{esc(skill or "—")}</h4>'
        f'<p>{esc(explanation)}</p></div>{link}</div>'
    )


def skills_summary(matched, review, missing) -> str:
    """One sentence that counts the required skills in each group."""
    m, r, x = len(matched or []), len(review or []), len(missing or [])
    total = m + r + x
    if not total:
        return ""
    return f"من {total} مهارة مطلوبة: {m} متطابقة، {r} تحتاج مراجعة، {x} ناقصة."


def responsibilities_summary(block: dict) -> str:
    """Counts for the responsibilities check, worded apart from missing skills."""
    covered = len(block.get("matched_responsibilities") or [])
    not_covered = len(block.get("missing_responsibilities") or [])
    total = covered + not_covered
    if not total:
        return ""
    return f"{covered} من {total} مسؤولية مغطّاة في السيرة."


RESPONSIBILITIES_NOTE = (
    "المسؤوليات محور لوحده، غير محور المهارات: «مهارات ناقصة» بتعدّ مهارات مطلوبة بالاسم مش موجودة "
    "في سيرتك، أما المسؤوليات فبتتقارن بالمعنى مع خبراتك ومشاريعك. «غير مغطّاة» يعني أقرب جزء في "
    "السيرة تشابهه مع المسؤولية دي أقل من الحد المطلوب، والنسبة اللي جنبها هي درجة التشابه دي. "
    "ده مش نقص مهارة، وبيتحسب في درجة المسؤوليات بس."
)
