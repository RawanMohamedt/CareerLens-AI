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
  --cl-muted: #64748b;
  --cl-line: #e2e8f0;
  --cl-bg: #f4f7fb;
  --cl-card: #ffffff;
  --cl-brand: #0f766e;
  --cl-brand-2: #1e3a8a;
  --cl-ok: #16a34a;
  --cl-ok-bg: #dcfce7;
  --cl-warn: #d97706;
  --cl-warn-bg: #fef3c7;
  --cl-bad: #dc2626;
  --cl-bad-bg: #fee2e2;
}
html, body, .stApp, .stApp * { font-family: 'Cairo', 'Segoe UI', Tahoma, sans-serif; }
html, body { color-scheme: light; }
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
  background: linear-gradient(135deg, var(--cl-brand) 0%, var(--cl-brand-2) 100%);
  color: #fff; border-radius: 24px; padding: 34px 36px; margin-bottom: 22px;
  position: relative; overflow: hidden; box-shadow: 0 18px 40px -18px rgba(30,58,138,.55);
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
.cl-hero p { color: #dbeafe; margin: 12px 0 0; font-size: 1.05rem; line-height: 1.8; max-width: 640px; }
.cl-steps { display: flex; gap: 10px; margin-top: 20px; flex-wrap: wrap; position: relative; z-index: 1; }
.cl-step {
  background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.22);
  border-radius: 999px; padding: 6px 16px; font-size: .92rem; font-weight: 600;
}
.cl-step b { background: #fff; color: var(--cl-brand-2); border-radius: 50%;
  width: 22px; height: 22px; display: inline-flex; align-items: center; justify-content: center;
  margin-left: 8px; font-size: .8rem; }

/* generic cards */
.cl-card-title { display: flex; align-items: center; gap: 10px; font-weight: 800; font-size: 1.15rem; margin: 0 0 4px; }
.cl-card-title .cl-num { background: var(--cl-brand); color: #fff; width: 28px; height: 28px; border-radius: 9px;
  display: inline-flex; align-items: center; justify-content: center; font-size: .9rem; }
.cl-card-sub { color: var(--cl-muted); font-size: .9rem; margin-bottom: 8px; }
[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--cl-card); border-radius: 20px !important; border: 1px solid var(--cl-line) !important;
  box-shadow: 0 6px 24px -14px rgba(15,23,42,.25);
}
[data-testid="stFileUploaderDropzone"] { border: 2px dashed #94a3b8; border-radius: 14px; background: #f8fafc; }
[data-testid="stFileUploaderDropzone"]:hover { border-color: var(--cl-brand); background: #f0fdfa; }
.stTextArea textarea { border-radius: 14px; direction: rtl; background: #ffffff !important; color: var(--cl-ink) !important; -webkit-text-fill-color: var(--cl-ink); border: 1px solid #cbd5e1; }
.stTextArea textarea::placeholder { color: #94a3b8 !important; -webkit-text-fill-color: #94a3b8; }
.stTextInput input { background: #ffffff !important; color: var(--cl-ink) !important; -webkit-text-fill-color: var(--cl-ink); }
[data-testid="stFileUploaderFileName"] { color: var(--cl-ink) !important; }
[data-testid="stFileUploaderDropzone"] button { background: #ffffff; color: var(--cl-ink); border: 1px solid var(--cl-line); }
.stButton > button { border-radius: 14px; font-weight: 700; padding: .6rem 1.4rem; border: 1px solid var(--cl-line); }
.stButton > button[kind="primary"] {
  background: linear-gradient(135deg, var(--cl-brand), var(--cl-brand-2)); border: none; color: #fff;
  font-size: 1.1rem; padding: .85rem 1rem; box-shadow: 0 10px 24px -10px rgba(30,58,138,.7);
}
.stButton > button[kind="primary"]:hover { filter: brightness(1.08); }
[data-testid="stExpander"] { border-radius: 16px; border: 1px solid var(--cl-line); background: #fff; }
.stTabs [data-baseweb="tab"] { font-weight: 700; }

/* section heading */
.cl-section { display: flex; align-items: center; gap: 10px; margin: 34px 0 14px; }
.cl-section h2 { margin: 0; padding: 0; font-size: 1.5rem; font-weight: 800; }
.cl-section::before { content: ''; width: 6px; height: 28px; border-radius: 6px;
  background: linear-gradient(180deg, var(--cl-brand), var(--cl-brand-2)); }
.cl-section small { color: var(--cl-muted); font-size: .9rem; font-weight: 400; margin-right: auto; }

/* candidate */
.cl-cand { display: flex; align-items: center; gap: 16px; }
.cl-avatar { width: 58px; height: 58px; border-radius: 18px; flex: none;
  background: linear-gradient(135deg, var(--cl-brand), var(--cl-brand-2)); color: #fff;
  display: flex; align-items: center; justify-content: center; font-size: 1.5rem; font-weight: 800; }
.cl-cand h3 { margin: 0; padding: 0; font-size: 1.35rem; font-weight: 800; }
.cl-badge { display: inline-block; background: #e0f2fe; color: #075985; border-radius: 999px;
  padding: 3px 12px; font-size: .85rem; font-weight: 700; margin-top: 4px; }
.cl-contacts { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }
.cl-contact { background: #f1f5f9; border-radius: 12px; padding: 6px 12px; font-size: .88rem; color: #334155; }
.cl-contact.off { opacity: .5; }
.cl-contact bdi { direction: ltr; unicode-bidi: isolate; }

/* score overview */
.cl-overview { display: flex; gap: 28px; align-items: center; background: #fff; border: 1px solid var(--cl-line);
  border-radius: 24px; padding: 28px 32px; box-shadow: 0 10px 30px -16px rgba(15,23,42,.3); }
.cl-ring { --p: 0; --c: var(--cl-ok); width: 168px; height: 168px; border-radius: 50%; flex: none;
  background: conic-gradient(var(--c) calc(var(--p) * 1%), #e5e7eb 0);
  display: flex; align-items: center; justify-content: center; }
.cl-ring-in { width: 130px; height: 130px; border-radius: 50%; background: #fff; display: flex;
  flex-direction: column; align-items: center; justify-content: center; }
.cl-ring-in b { font-size: 2.4rem; font-weight: 800; line-height: 1; color: var(--c); direction: ltr; }
.cl-ring-in span { font-size: .8rem; color: var(--cl-muted); margin-top: 4px; }
.cl-ov-body { flex: 1; min-width: 0; }
.cl-ov-job { color: var(--cl-muted); font-size: .95rem; }
.cl-ov-job strong { color: var(--cl-ink); }
.cl-status { display: inline-block; border-radius: 12px; padding: 6px 16px; font-weight: 800; font-size: 1.1rem; margin: 8px 0; }
.cl-ov-note { color: var(--cl-muted); font-size: .9rem; line-height: 1.8; }
.cl-tone-ok { --c: var(--cl-ok); } .cl-tone-ok.cl-status { background: var(--cl-ok-bg); color: #166534; }
.cl-tone-mid { --c: #0d9488; } .cl-tone-mid.cl-status { background: #ccfbf1; color: #115e59; }
.cl-tone-warn { --c: var(--cl-warn); } .cl-tone-warn.cl-status { background: var(--cl-warn-bg); color: #92400e; }
.cl-tone-bad { --c: var(--cl-bad); } .cl-tone-bad.cl-status { background: var(--cl-bad-bg); color: #991b1b; }

.cl-alert { display: flex; gap: 12px; align-items: flex-start; background: var(--cl-warn-bg); color: #78350f;
  border: 1px solid #fcd34d; border-radius: 16px; padding: 14px 18px; margin-top: 14px; line-height: 1.8; }
.cl-alert .ic { font-size: 1.3rem; }
.cl-alert bdi { direction: ltr; unicode-bidi: isolate; }

/* sub scores */
.cl-subgrid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
.cl-sub { background: #fff; border: 1px solid var(--cl-line); border-radius: 18px; padding: 18px;
  box-shadow: 0 6px 20px -14px rgba(15,23,42,.3); border-top: 5px solid var(--c, var(--cl-ok)); }
.cl-sub-head { display: flex; justify-content: space-between; align-items: baseline; }
.cl-sub-name { font-weight: 800; font-size: 1rem; }
.cl-sub-w { font-size: .78rem; color: var(--cl-muted); background: #f1f5f9; border-radius: 999px; padding: 2px 9px; }
.cl-sub-val { font-size: 2rem; font-weight: 800; color: var(--c); margin: 6px 0 8px; direction: ltr; text-align: right; }
.cl-bar { height: 9px; background: #e5e7eb; border-radius: 999px; overflow: hidden; direction: ltr; }
.cl-bar > i { display: block; height: 100%; border-radius: 999px; background: var(--c, var(--cl-ok)); }
.cl-sub-detail { margin-top: 10px; font-size: .8rem; color: var(--cl-muted); line-height: 1.6; }
.cl-sub-na { font-size: .75rem; color: var(--cl-muted); }

/* skills */
.cl-skillgrid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
.cl-skillcol { background: #fff; border: 1px solid var(--cl-line); border-radius: 18px; padding: 16px 18px; min-height: 120px; }
.cl-skillcol h4 { margin: 0 0 12px; font-size: 1rem; font-weight: 800; display: flex; align-items: center; gap: 8px; }
.cl-count { font-size: .8rem; border-radius: 999px; padding: 1px 10px; font-weight: 800; }
.cl-chip { display: inline-block; padding: 5px 13px; margin: 4px; border-radius: 999px; font-size: .88rem; font-weight: 600;
  background: #e0f2fe; color: #075985; direction: ltr; unicode-bidi: isolate; }
.cl-chip-ok { background: var(--cl-ok-bg); color: #166534; }
.cl-chip-review { background: var(--cl-warn-bg); color: #92400e; }
.cl-chip-missing { background: var(--cl-bad-bg); color: #991b1b; }
.cl-skillcol.ok { border-top: 5px solid var(--cl-ok); }
.cl-skillcol.review { border-top: 5px solid var(--cl-warn); }
.cl-skillcol.missing { border-top: 5px solid var(--cl-bad); }
.cl-skillcol.ok .cl-count { background: var(--cl-ok-bg); color: #166534; }
.cl-skillcol.review .cl-count { background: var(--cl-warn-bg); color: #92400e; }
.cl-skillcol.missing .cl-count { background: var(--cl-bad-bg); color: #991b1b; }
.cl-empty { color: #94a3b8; font-size: .9rem; }

/* responsibilities */
.cl-resp { display: flex; align-items: center; gap: 12px; padding: 10px 0; border-bottom: 1px dashed var(--cl-line); }
.cl-resp:last-child { border-bottom: none; }
.cl-resp-t { flex: 1; font-size: .92rem; line-height: 1.7; direction: auto; text-align: start; }
.cl-resp-s { font-weight: 800; font-size: .85rem; border-radius: 999px; padding: 2px 10px; direction: ltr; }
.cl-resp-s.ok { background: var(--cl-ok-bg); color: #166534; }
.cl-resp-s.no { background: var(--cl-bad-bg); color: #991b1b; }

/* resources */
.cl-res { background: #fff; border: 1px solid var(--cl-line); border-radius: 18px; padding: 16px 20px; margin-bottom: 12px;
  display: flex; justify-content: space-between; gap: 16px; align-items: center; }
.cl-res h4 { margin: 0 0 4px; font-size: 1.02rem; font-weight: 800; }
.cl-res p { margin: 0; color: var(--cl-muted); font-size: .88rem; line-height: 1.7; }
.cl-res a { white-space: nowrap; text-decoration: none; background: linear-gradient(135deg, var(--cl-brand), var(--cl-brand-2));
  color: #fff !important; padding: 8px 18px; border-radius: 12px; font-weight: 700; font-size: .9rem; }
.cl-success { background: var(--cl-ok-bg); color: #166534; border-radius: 16px; padding: 16px 20px; font-weight: 700; }

@media (max-width: 820px) {
  .cl-subgrid { grid-template-columns: repeat(2, 1fr); }
  .cl-skillgrid { grid-template-columns: 1fr; }
  .cl-overview { flex-direction: column; text-align: center; }
  .cl-res { flex-direction: column; align-items: stretch; }
  .cl-hero { padding: 24px 20px; }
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
    return one_line(f'<div class="cl-subgrid">{"".join(cards)}</div>')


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
        + col("ok", "متطابقة", "", matched, "cl-chip-ok")
        + col("review", "تحتاج مراجعة", "", review, "cl-chip-review")
        + col("missing", "ناقصة", "", missing, "cl-chip-missing")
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
        rows.append(f'<div class="cl-resp"><span class="cl-resp-s no">ناقصة</span><span class="cl-resp-t">{esc(text)}</span></div>')
    return one_line("".join(rows)) if rows else ""


def resource_html(skill: str, explanation: str, name: str, url: str) -> str:
    link = f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(name or "افتحي المصدر")} ↗</a>' if url else ""
    return one_line(
        f'<div class="cl-res"><div><h4>{esc(skill or "—")}</h4>'
        f'<p>{esc(explanation)}</p></div>{link}</div>'
    )
