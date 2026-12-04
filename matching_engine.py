import os
import re
from datetime import date

import numpy as np

# Do not let a slow model download hang the app (seconds).
os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "30")
os.environ.setdefault("HF_HUB_ETAG_TIMEOUT", "10")

# sentence_transformers pulls in torch (several seconds), so it is imported
# the first time the model is needed instead of when this module is imported.
SentenceTransformer = None
util = None

# ===================================================
# 1. Configuration
# ===================================================

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

ACCEPTANCE_THRESHOLD = 85

# Weight of each axis in the overall score (they add up to 100).
WEIGHTS = {
    "skills": 45,
    "responsibilities": 25,
    "experience": 20,
    "education": 10,
}

# Experience and education only count in proportion to how relevant the CV is.
# Relevance is the weighted average of the skills and responsibilities scores.
# At or above RELEVANCE_FULL_CREDIT both count fully; below it they are scaled
# down by (relevance / RELEVANCE_FULL_CREDIT) squared. The weights above and
# the status thresholds are not affected.
RELEVANCE_FULL_CREDIT = 50.0

SKILL_MATCH_THRESHOLD = 0.72
SKILL_REVIEW_THRESHOLD = 0.55
RESPONSIBILITY_THRESHOLD = 0.48
EDUCATION_FIELD_THRESHOLD = 0.40

# Words that name a degree level. Two-letter codes (bs, ms, ma, ba) are handled
# separately below, because "MS Office" in an education line must never count as
# a master's degree.
DEGREE_LEVELS = {
    "bachelor": 1,
    "bachelors": 1,
    "bsc": 1,
    "bcom": 1,
    "beng": 1,
    "licentiate": 1,
    "faculty of": 1,
    "undergraduate": 1,
    "major": 1,
    "master": 2,
    "masters": 2,
    "msc": 2,
    "mba": 2,
    "meng": 2,
    "mphil": 2,
    "phd": 3,
    "doctor": 3,
    "doctorate": 3,
}

# Degrees written with dots ("B.Sc.", "M.S.", "Ph.D.") only match once the dots
# are gone, so they are read from a dotted-free copy of the text.
SHORT_DEGREE_CODES = {
    "bs": 1,
    "bsc": 1,
    "ba": 1,
    "bcom": 1,
    "beng": 1,
    "ms": 2,
    "msc": 2,
    "ma": 2,
    "mba": 2,
    "meng": 2,
    "mphil": 2,
    "phd": 3,
}

# Words that turn a two-letter code into a software name rather than a degree.
_NOT_A_DEGREE_AFTER = frozenset({
    "office", "excel", "word", "powerpoint", "project", "sql", "access", "teams",
    "windows", "dos", "visual", "azure", "visio", "outlook", "sharepoint",
    "dynamics", "crm",
})

# Words that link a code to the degree it names ("MS in Computer Science").
_DEGREE_LINK_WORDS = frozenset({"in", "of", "degree", "thesis", "program", "programme"})


# Arabic degree names, because the text normaliser keeps only Latin characters.
# CVs here often write the degree in Arabic ("بكالوريوس هندسة الحاسبات").
ARABIC_DEGREE_LEVELS = (
    ("بكالوريوس", 1),
    ("بكالريوس", 1),
    ("ليسانس", 1),
    ("ماجستير", 2),
    ("دكتوراه", 3),
    ("دكتوراة", 3),
)


def _arabic_degree_level(degree_text):
    raw = str(degree_text or "")
    best = 0
    for word, level in ARABIC_DEGREE_LEVELS:
        if word in raw:
            best = max(best, level)
    return best


def _compact_degree_level(degree_text):
    """Level of a degree written with dots or as a two-letter code, or 0."""
    tokens = re.sub(r"\.", "", normalize_text(degree_text)).split()
    best = 0
    for position, token in enumerate(tokens):
        level = SHORT_DEGREE_CODES.get(token)
        if not level:
            continue
        following = tokens[position + 1] if position + 1 < len(tokens) else ""
        if following in _NOT_A_DEGREE_AFTER:
            continue
        # A short code counts when it opens the text ("BS Computer Science") or is
        # linked to the degree ("MS in ..."). Anywhere else it is a tool name.
        if position == 0 or following in _DEGREE_LINK_WORDS:
            best = max(best, level)
    return best

_model = None
_model_failed = False


def load_model():
    global _model
    global _model_failed
    global SentenceTransformer, util
    if _model is None and not _model_failed:
        try:
            if SentenceTransformer is None:
                from sentence_transformers import SentenceTransformer as _ST, util as _util
                SentenceTransformer, util = _ST, _util
            _model = SentenceTransformer(MODEL_NAME)
        except Exception:
            # Offline or download failed: use the token-overlap fallback
            # instead of failing or retrying on every call.
            _model_failed = True
    return _model


def get_model():
    return load_model()


# ===================================================
# 2. Text Normalization & Phrase Matching Helpers
# ===================================================

def to_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        expanded = []
        for item in value:
            if isinstance(item, str) and "\n" in item:
                expanded.extend(line.strip() for line in item.splitlines() if line.strip())
            else:
                expanded.append(item)
        return expanded
    if isinstance(value, str):
        return [line.strip() for line in value.splitlines() if line.strip()]
    return [value]


def clean_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        return " ".join(clean_text(item) for item in value if clean_text(item))
    if isinstance(value, dict):
        ignored = {"dates", "grade", "institution", "company"}
        return " ".join(
            clean_text(v)
            for k, v in value.items()
            if k.lower() not in ignored and v is not None
        )
    return str(value).strip()


SKILL_SYNONYM_REPLACEMENTS = [
    (r"\bux\s*/\s*ui\b", "ui ux"),
    (r"\bui\s*/\s*ux\b", "ui ux"),
    (r"\bux\s+research\b", "user research"),
    (r"\busability\s+testing\b", "usability"),
    (r"\busability\s+reviews\b", "usability"),
    (r"\bresponsive\s+interfaces\b", "responsive design"),
]


def normalize_text(text):
    text = str(text).lower()
    text = text.replace("&", " and ")
    for pat, repl in SKILL_SYNONYM_REPLACEMENTS:
        text = re.sub(pat, repl, text)
    text = re.sub(r"[^a-z0-9+#. ]", " ", text)
    return " ".join(text.split())


def contains_phrase(text, phrase):
    """
    Match whole phrases while preventing 'C' from falsely matching 'C++' or 'C#',
    and supporting '.js' variations (e.g. 'node.js' vs 'nodejs').
    """
    text_norm = normalize_text(text)
    phrase_norm = normalize_text(phrase)
    if not text_norm or not phrase_norm:
        return False

    pattern = r"(?<![a-z0-9+#])" + re.escape(phrase_norm) + r"(?![a-z0-9+#])"
    if re.search(pattern, text_norm):
        return True

    # Support Node.js <-> nodejs / React.js <-> reactjs
    if ".js" in phrase_norm or ".js" in text_norm:
        t_no_dot = text_norm.replace(".js", "js")
        p_no_dot = phrase_norm.replace(".js", "js")
        pattern_js = r"(?<![a-z0-9+#])" + re.escape(p_no_dot) + r"(?![a-z0-9+#])"
        return bool(re.search(pattern_js, t_no_dot))

    return False



# ===================================================
# 2b. Input Contract: job requirements and CV experience
# ===================================================

_YEARS_RANGE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:-|\u2013|to)\s*(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)", re.I)
_YEARS_SINGLE = re.compile(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)", re.I)


def parse_required_years(value):
    """
    Turn experience requirements into one number: the minimum years asked for.

    "5+ years" -> 5, "3 years of design experience" -> 3, "0-2 years" -> 0,
    ["2+ years in UX", "5 years overall"] -> 5 (the largest minimum).
    A plain number is returned as is. Nothing parseable -> 0.
    """
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)

    best = 0.0
    for item in to_list(value):
        if isinstance(item, (int, float)):
            best = max(best, float(item))
            continue
        text = str(item)
        range_match = _YEARS_RANGE.search(text)
        if range_match:
            best = max(best, float(range_match.group(1)))
            continue
        single = _YEARS_SINGLE.search(text)
        if single:
            best = max(best, float(single.group(1)))
    return best


def normalize_job_requirements(job_data):
    """
    Map the job analyzer output onto the keys the matching engine reads.

    The analyzer returns preferred_skills and experience_requirements; the engine
    reads optional_skills and required_experience_years. Keys that already use the
    engine names win, so already-normalized input passes through unchanged.
    """
    job = dict(job_data or {})

    if not job.get("optional_skills"):
        job["optional_skills"] = to_list(job.get("preferred_skills"))

    if not job.get("required_experience_years"):
        job["required_experience_years"] = parse_required_years(
            job.get("experience_requirements")
        )

    return job


_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
_PRESENT_WORDS = ("present", "current", "now", "ongoing", "to date", "till date")
# Whole words only: "unknown" and "knowledge" contain "now" but are not an end date.
_PRESENT_RE = re.compile(
    r"\b(?:present|current|currently|now|ongoing|to\s*date|till\s*date)\b", re.I
)
# A season is an approximate period, counted as its three calendar months
# (northern hemisphere: spring = Mar-May, summer = Jun-Aug, autumn = Sep-Nov,
# winter = Dec-Feb). "Summer 2021" therefore counts as 3 months, not a full year.
_SEASON_START_MONTH = {"spring": 3, "summer": 6, "autumn": 9, "fall": 9, "winter": 12}
_YEAR_ONLY_RE = re.compile(r"(?:19|20)\d{2}")
_DATE_TOKEN = re.compile(
    r"(?:(?P<mon>jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*,?\s*)?(?P<y1>(?:19|20)\d{2})"
    r"|(?P<m2>\d{1,2})\s*[/.\-]\s*(?P<y2>(?:19|20)\d{2})",
    re.I,
)


def _month_index(year, month):
    return year * 12 + (month - 1)


def _season_start_month(text):
    """First month of a season named in the text, or None."""
    low = str(text).lower()
    for word, month in _SEASON_START_MONTH.items():
        if re.search(rf"\b{word}\b", low):
            return month
    return None


def parse_date_range(text, today=None):
    """
    Return (start, end) as month indexes from a range like 'Jan 2022 - Present', or None.

    The end is exclusive and every month that was worked is counted:
    "Jan 2022 - Dec 2023" is 24 months, and a one-month job is 1 month. A year on
    its own ("2020 - 2022") is read as the start of that year, so it stays 24
    months. An open range ends at the current month, so the current part-month is
    not counted. A season plus a year ("Summer 2021") is counted as three months.
    """
    if not text:
        return None
    today = today or date.today()
    raw = str(text)

    points = []  # (month index, whether the point names a month)
    for m in _DATE_TOKEN.finditer(raw):
        if m.group("y1"):
            month = _MONTHS.get((m.group("mon") or "jan").lower()[:3], 1)
            points.append((_month_index(int(m.group("y1")), month), bool(m.group("mon"))))
        else:
            month = int(m.group("m2"))
            if 1 <= month <= 12:
                points.append((_month_index(int(m.group("y2")), month), True))

    is_open = bool(_PRESENT_RE.search(raw))
    now_idx = _month_index(today.year, today.month)

    if is_open and points:
        return points[0][0], now_idx
    if len(points) >= 2:
        start = points[0][0]
        # A month at the end of the range was worked, so it counts.
        end = points[1][0] + (1 if points[1][1] else 0)
        if end > start:
            return start, end
        if points[0][0] == points[1][0] and not points[0][1] and not points[1][1]:
            # "2020 - 2020": the same year twice, read as that year.
            return start, start + 12
        return None
    if len(points) == 1:
        season = _season_start_month(raw)
        if season:
            start = _month_index(points[0][0] // 12, season)
            return start, start + 3
        # A single year such as "2023" counts as that year only.
        return points[0][0], points[0][0] + 12
    return None


def _experience_date_text(item):
    """Text to read dates from: the dates field of an entry, or the entry itself."""
    if isinstance(item, dict):
        return item.get("dates")
    return clean_text(item)


def compute_experience_years_details(experience_items, today=None):
    """
    Years of work experience from the dates, plus what could not be read.

    Overlapping periods are merged so parallel jobs are not double counted. An
    entry that is text rather than a dict is read from the line itself, so a CV
    whose experience arrives as one block of text still counts. Returns
    {"years", "dated_entries", "unreadable_dates", "entries"}; a date that names a
    year but cannot be read is listed in unreadable_dates instead of being guessed.
    """
    items = to_list(experience_items)
    ranges = []
    unreadable = []
    for item in items:
        text = _experience_date_text(item)
        parsed = parse_date_range(text, today=today)
        if parsed:
            ranges.append(parsed)
        elif text and _YEAR_ONLY_RE.search(str(text)):
            unreadable.append(clean_text(text))

    if not ranges:
        return {
            "years": 0.0,
            "dated_entries": 0,
            "unreadable_dates": unreadable,
            "entries": len(items),
        }

    ranges.sort()
    merged = [list(ranges[0])]
    for start, end in ranges[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])

    months = sum(end - start for start, end in merged)
    return {
        "years": round(months / 12.0, 1),
        "dated_entries": len(ranges),
        "unreadable_dates": unreadable,
        "entries": len(items),
    }


def compute_experience_years(experience_items, today=None):
    """
    Total years of work experience from experience[].dates.

    Overlapping periods are merged so parallel jobs are not double counted. See
    compute_experience_years_details() for what could not be read.
    """
    return compute_experience_years_details(experience_items, today=today)["years"]


def expand_entry_texts(items):
    """
    Split experience/project entries into one text per bullet.

    A dict entry with a description list becomes one text per bullet, so each
    bullet can be compared with a job responsibility on its own instead of
    being averaged into one long blob. Entries without bullets stay one text.
    """
    texts = []
    for item in to_list(items):
        if isinstance(item, dict):
            bullets = [clean_text(b) for b in to_list(item.get("description")) if clean_text(b)]
            if bullets:
                texts.extend(bullets)
                continue
            fallback = clean_text(item).strip()
            if fallback:
                texts.append(fallback)
        else:
            text = clean_text(item)
            if text:
                texts.append(text)
    return texts


def _token_overlap_similarity(text1: str, text2: str) -> float:
    """Fallback similarity when SentenceTransformer model is offline/unavailable."""
    t1 = set(normalize_text(text1).split())
    t2 = set(normalize_text(text2).split())
    if not t1 or not t2:
        return 0.0
    return len(t1 & t2) / max(1, min(len(t1), len(t2)) * 0.5 + max(len(t1), len(t2)) * 0.5)


def compute_similarity_matrix(candidate_items, target_items):
    c_texts = [clean_text(item) for item in candidate_items]
    t_texts = [clean_text(item) for item in target_items]

    c_valid = [t for t in c_texts if t]
    t_valid = [t for t in t_texts if t]

    if not c_valid or not t_valid:
        return None, [], []

    model = load_model()
    if model is not None:
        c_embeddings = model.encode(c_valid, convert_to_numpy=True, normalize_embeddings=True)
        t_embeddings = model.encode(t_valid, convert_to_numpy=True, normalize_embeddings=True)
        sim_matrix = np.matmul(c_embeddings, t_embeddings.T)
        return sim_matrix, c_valid, t_valid

    # Fallback matrix using token overlap if model not loaded
    sim_matrix = np.zeros((len(c_valid), len(t_valid)), dtype=float)
    for i, c_str in enumerate(c_valid):
        for j, t_str in enumerate(t_valid):
            sim_matrix[i, j] = _token_overlap_similarity(c_str, t_str)
    return sim_matrix, c_valid, t_valid


def best_semantic_match(candidate_items, target_items):
    sim_matrix, c_valid, t_valid = compute_similarity_matrix(candidate_items, target_items)
    if sim_matrix is None:
        return 0.0
    best_per_target = np.max(sim_matrix, axis=0)
    return float(np.mean(best_per_target))


# ===================================================
# 2c. Skill normalization, alternatives and match reasons
# ===================================================

# Spelling variants mapped to one canonical form, applied to CV skills,
# required skills and CV text alike. Each pair is (regex on normalized text, replacement).
SKILL_ALIASES = [
    # A standalone "JS" or "TS" only: "Node.js" and "Vue.js" must keep their ".js".
    (r"(?<![a-z0-9.])js\b", "javascript"),
    (r"(?<![a-z0-9.])ts\b", "typescript"),
    (r"\bpostgres\b", "postgresql"),
    (r"\bk8s\b", "kubernetes"),
    (r"\brestful\b", "rest"),
    (r"\bapis\b", "api"),
    (r"\b(?:sql|relational) databases?\b", "sql"),
    (r"\brdbms\b", "sql"),
    (r"\bcolour\b", "color"),
    (r"\bcolours\b", "color"),
]

# Trailing words that only describe the kind of skill ("Python Programming").
_GENERIC_SKILL_SUFFIX = re.compile(r"\s+(?:programming|framework|language|skills?)$")

# Leading words that only say how much or what kind of knowledge is wanted
# ("Good communication skills", "Basic knowledge of user research").
_SKILL_LEAD_IN = re.compile(
    r"^(?:(?:good|strong|solid|basic|excellent|advanced|proficient in|proficiency in|expert in|"
    r"knowledge of|understanding of|experience with|experience in|familiarity with|"
    r"hands on experience with)\s+)+"
)

# A specific tool that satisfies a more general requirement.
# One direction only: PostgreSQL covers "SQL", but "SQL" never covers "PostgreSQL".
SKILL_IMPLIES = {
    "postgresql": ["sql"],
    "mysql": ["sql"],
    "mariadb": ["sql"],
    "sqlite": ["sql"],
    "sql server": ["sql"],
    "mssql": ["sql"],
    "git": ["version control"],
    "github": ["version control", "git"],
    "gitlab": ["version control", "git"],
}

_OR_SPLIT = re.compile(r"\s+or\s+|\s*\|\s*", re.I)


def canonical_skill(text):
    """Normalized skill text with aliases applied and generic suffixes dropped."""
    norm = normalize_text(text)
    for pat, repl in SKILL_ALIASES:
        norm = re.sub(pat, repl, norm)
    norm = _SKILL_LEAD_IN.sub("", norm)
    norm = _GENERIC_SKILL_SUFFIX.sub("", norm)
    return " ".join(norm.split())


def split_alternatives(requirement):
    """
    'FastAPI OR Django' -> ['FastAPI', 'Django']. Any one alternative is enough.
    Compound requirements ('Figma: a, b, c') and plain skills are returned whole.
    """
    text = clean_text(requirement)
    if ":" in text or "(" in text:
        return [text]
    parts = [p.strip() for p in _OR_SPLIT.split(text) if p.strip()]
    if len(parts) < 2:
        return [text]
    # "Portfolio of web or mobile product work": the left side is an unfinished
    # phrase ("... of web"), so the "or" joins two modifiers, not two skills.
    if any(_PREPOSITION.search(p) or _is_unfinished_phrase(p) for p in parts[:-1]):
        return [text]
    return parts


def _is_unfinished_phrase(part):
    """'Portfolio showing web' (an -ing word, or three or more words) is not a skill name."""
    words = part.split()
    return len(words) >= 3 or any(w.lower().endswith("ing") and len(w) > 4 for w in words[1:])


_PREPOSITION = re.compile(r"\b(?:of|in|for|with|on|to|using|across|between)\b", re.I)

_PORTFOLIO_REQ = re.compile(
    r"^(?:(?:a|an|your|strong|solid|public|online|personal|professional|design|product)\s+)*"
    r"(?:portfolio|work samples?|case studies)\b",
    re.I,
)
_PORTFOLIO_EVIDENCE = [
    (re.compile(r"\bportfolio\b|behance\.net|dribbble\.com", re.I), "a portfolio link or label"),
    (re.compile(r"\bcase stud(?:y|ies)\b", re.I), "case studies"),
    (re.compile(r"\bview project\b|\blive demo\b|\bdemo link\b|github\.com/\S+/\S+", re.I), "project links"),
]


def portfolio_evidence(cv_text, contact_info=None):
    """What in the CV shows a portfolio: a portfolio link or label, case studies, project links."""
    contact_info = contact_info or {}
    if contact_info.get("portfolio"):
        return "a portfolio link"
    text = cv_text or ""
    for pattern, label in _PORTFOLIO_EVIDENCE:
        if pattern.search(text):
            return label
    return None


def _expand_candidates(candidate_clean):
    """(canonical form, original CV skill, implied-from or None) for every CV skill."""
    expanded = []
    for original in candidate_clean:
        canon = canonical_skill(original)
        if not canon:
            continue
        expanded.append((canon, original, None))
        for implied in SKILL_IMPLIES.get(canon, []):
            expanded.append((implied, original, canon))
    return expanded


_TRAILING_PARENS = re.compile(r"^(?P<head>[^()]+?)\s*\((?P<inner>[^()]+)\)\s*$")


def parse_compound_requirement(requirement):
    """
    Split a requirement written as a head skill plus qualifiers into (head, parts).

    "Figma (auto layout, components, variants)" -> ("Figma", ["auto layout", "components", "variants"])
    "Expert in Figma: components, variants"      -> ("Expert in Figma", ["components", "variants"])
    Returns None for a plain skill, or when there is only one qualifier
    ("Accessibility (WCAG)"), where the head skill alone decides.
    """
    text = clean_text(requirement)
    head = inner = None
    match = _TRAILING_PARENS.match(text)
    if match:
        head, inner = match.group("head"), match.group("inner")
    elif ":" in text:
        head, inner = text.split(":", 1)
    if not head or not inner:
        return None
    parts = [
        re.sub(r"^and\s+", "", p.strip(), flags=re.I)
        for p in re.split(r",|;|\band\b", inner)
    ]
    parts = [p for p in parts if normalize_text(p)]
    if len(parts) < 2:
        return None
    return head.strip(), parts


def _singular(term):
    return term[:-1] if len(term) > 4 and term.endswith("s") and not term.endswith("ss") else term


def _part_found(part, candidate_canons, full_canon):
    """Is one qualifier (e.g. 'components') in the CV skills or CV text? Plural forms count."""
    canon = canonical_skill(part)
    if not canon:
        return False
    for variant in {canon, _singular(canon)}:
        if any(contains_phrase(c, variant) for c in candidate_canons):
            return True
        if contains_phrase(full_canon, variant):
            return True
    return False


# Words that only describe the kind of skill. A requirement that is a CV skill plus
# one of these ("Python development") is still the same skill.
_FILLER_WORDS = {"development", "programming", "scripting", "experience", "knowledge",
                 "proficiency", "basics", "fundamentals", "tools", "technologies", "technology"}


def _is_more_general(cv_canon, req_canon):
    """True when the CV skill is only a broader part of the requirement.

    "sql" is more general than "sql server administration" (its words are a strict
    part of the requirement and the rest is more than filler) and than "postgresql"
    (SKILL_IMPLIES lists one tool covering the general skill, never the reverse).
    """
    if not cv_canon or not req_canon or cv_canon == req_canon:
        return False
    if cv_canon in SKILL_IMPLIES.get(req_canon, []):
        return True
    if any(cv_canon in SKILL_IMPLIES.get(t, []) for t in req_canon.split()):
        return True
    cv_tokens, req_tokens = cv_canon.split(), req_canon.split()
    if len(cv_tokens) < len(req_tokens) and contains_phrase(req_canon, cv_canon):
        extra = [t for t in req_tokens if t not in cv_tokens]
        return any(t not in _FILLER_WORDS for t in extra)
    return False


def _word_related(a, b):
    """True when two skill words are the same word or a form of the same word."""
    if a == b:
        return True
    if len(a) >= 4 and len(b) >= 4 and (a.startswith(b) or b.startswith(a)):
        return True
    common = 0
    for ca, cb in zip(a, b):
        if ca != cb:
            break
        common += 1
    return common >= 5


def _name_words_covered(inner, outer):
    """True when every skill word of `inner` has a matching word in `outer`."""
    outer_words = [w for w in outer.split() if w not in _FILLER_WORDS]
    seen = 0
    for word in inner.split():
        if word in _FILLER_WORDS:
            continue
        if not any(_word_related(word, other) for other in outer_words):
            return False
        seen += 1
    return seen > 0


def _can_confirm_match(cv_canon, req_canon):
    """True when a semantic score is backed by more than the score itself.

    Either one name's skill words all appear in the other ("data analysis" /
    "data analytics"), or the CV skill is a known tool for a word in the
    requirement. One shared word out of two ("machine learning" / "deep
    learning") is not enough, and neither is a score on its own ("sql" against
    "data warehousing"): those can only ask for a review.
    """
    if _name_words_covered(cv_canon, req_canon) or _name_words_covered(req_canon, cv_canon):
        return True
    return any(cv_canon in SKILL_IMPLIES.get(t, []) for t in req_canon.split())


def explain_skill_requirement(requirement, candidate_clean, full_cv_text="", contact_info=None):
    """
    Decide one required skill and say why.

    Returns {"requirement", "status" (matched/review/missing), "matched_with",
    "method", "similarity", "reason"}. Semantic similarity is added later by
    evaluate_skills_match for the requirements that stay missing here.
    """
    req = clean_text(requirement)
    result = {
        "requirement": req,
        "status": "missing",
        "matched_with": None,
        "method": None,
        "similarity": None,
        "reason": "",
    }
    candidates = _expand_candidates(candidate_clean)
    cand_norms = [normalize_text(c) for c in candidate_clean if normalize_text(c)]
    full_canon = canonical_skill(full_cv_text or " ".join(candidate_clean))
    alternatives = split_alternatives(req)

    # A portfolio requirement is met by a portfolio link or project links, not by a skill name.
    if _PORTFOLIO_REQ.match(req):
        evidence = portfolio_evidence(full_cv_text, contact_info)
        if evidence:
            result.update(
                status="matched",
                matched_with=evidence,
                method="portfolio",
                reason=f"The CV shows {evidence}, which covers '{req}'.",
            )
            return result

    # A head skill with qualifiers: the head decides if the skill is known,
    # the qualifiers say how much of the requirement is covered.
    compound = parse_compound_requirement(req)
    if compound:
        head, parts = compound
        head_result = explain_skill_requirement(head, candidate_clean, full_cv_text, contact_info)
        head_ok = head_result["status"] == "matched"
        cand_canons = [c for c, _, _ in candidates]
        found = [p for p in parts if _part_found(p, cand_canons, full_canon)]
        missing = [p for p in parts if p not in found]
        ratio = len(found) / len(parts)

        if head_ok and ratio >= 0.6:
            status = "matched"
        elif head_ok or ratio >= 0.3:
            status = "review"
        else:
            status = "missing"

        if status == "matched":
            reason = f"'{head_result['matched_with']}' found; covers {', '.join(found)}"
            reason += f" (not found: {', '.join(missing)})." if missing else "."
        elif status == "review":
            lead = f"'{head_result['matched_with']}' found" if head_ok else f"'{head}' not found"
            reason = (
                f"Partial: {lead}; found {', '.join(found) or 'none of the details'}"
                f"; not found: {', '.join(missing) or 'none'}."
            )
        else:
            reason = f"'{head}' and its details ({', '.join(parts)}) were not found in the CV."
        result.update(
            status=status,
            matched_with=head_result["matched_with"] if head_ok else None,
            method="compound",
            reason=reason,
            parts={"found": found, "missing": missing},
        )
        return result

    partial = None  # a broader CV skill seen for a more specific requirement
    for alt in alternatives:
        alt_canon = canonical_skill(alt)
        if not alt_canon:
            continue
        short = len(alt_canon.split()) <= 3

        for canon, original, implied_from in candidates:
            if alt_canon == canon:
                if implied_from:
                    method, why = "implied", f"'{original}' is a specific {alt_canon.upper() if len(alt_canon) <= 4 else alt_canon} tool, so it covers '{alt}'."
                elif normalize_text(original) == normalize_text(alt):
                    method, why = "exact", f"CV lists '{original}'."
                else:
                    method, why = "alias", f"'{original}' is the same skill as '{alt}'."
            elif contains_phrase(canon, alt_canon):
                method, why = "contained", f"CV skill '{original}' includes '{alt}'."
            elif short and contains_phrase(alt_canon, canon):
                if _is_more_general(canon, alt_canon):
                    # "SQL" is part of "SQL Server Administration" but does not show it.
                    if partial is None:
                        partial = (alt, original)
                    continue
                method, why = "contained", f"Requirement '{alt}' includes CV skill '{original}'."
            else:
                continue
            result.update(status="matched", matched_with=original, method=method)
            if len(alternatives) > 1:
                why += f" Alternative '{alt}' of '{req}' is enough."
                result["method"] = "alternative" if method in ("exact", "contained", "alias") else method
            result["reason"] = why
            return result

        if short and contains_phrase(full_canon, alt_canon):
            result.update(
                status="matched",
                matched_with=alt,
                method="cv_text",
                reason=f"'{alt}' appears in the CV text but not in the skills list.",
            )
            return result

    if partial is not None:
        alt, original = partial
        result.update(
            status="review",
            matched_with=original,
            method="partial",
            reason=f"CV skill '{original}' is only part of '{alt}'; it does not show the full skill. Needs a human check.",
        )
        return result

    result["reason"] = "No CV skill matches by name, alias or alternative."
    return result


# ==========================================
# 3. Evaluation Component: Skills
# ==========================================

def evaluate_skills_match(candidate_skills, job_required_skills, job_optional_skills=None, full_cv_text="", contact_info=None):
    candidate_skills = to_list(candidate_skills)
    job_required_skills = to_list(job_required_skills)
    job_optional_skills = to_list(job_optional_skills)

    if not job_required_skills:
        return {
            "score": 100.0,
            "matched_required_skills": [],
            "review_required_skills": [],
            "missing_required_skills": [],
            "matched_optional_skills": [],
            "missing_optional_skills": [],
            "details": "No required skills specified in job description."
        }

    candidate_clean = [clean_text(s) for s in candidate_skills if clean_text(s)]
    candidate_norm = [normalize_text(s) for s in candidate_clean if normalize_text(s)]
    full_cv_norm = normalize_text(full_cv_text or " ".join(candidate_clean))

    matched_req = []
    review_req = []
    missing_req = []
    explanations = {}

    for req_skill in job_required_skills:
        req_clean = clean_text(req_skill)
        if not normalize_text(req_clean):
            continue

        explained = explain_skill_requirement(req_clean, candidate_clean, full_cv_text, contact_info)
        explanations[req_clean] = explained
        if explained["status"] == "matched":
            matched_req.append(req_clean)
        elif explained["status"] == "review":
            review_req.append(req_clean)
        else:
            missing_req.append(req_clean)

    # Semantic Fallback for unmatched required skills
    if missing_req and candidate_clean:
        sim_matrix, c_valid, t_valid = compute_similarity_matrix(candidate_clean, missing_req)
        if sim_matrix is not None:
            still_missing = []
            for j, t_skill in enumerate(t_valid):
                col = sim_matrix[:, j] if sim_matrix.shape[0] > 0 else None
                max_sim = float(np.max(col)) if col is not None else 0.0
                best_cv = c_valid[int(np.argmax(col))] if col is not None else None
                entry = explanations.get(t_skill)
                if entry is not None:
                    entry["similarity"] = round(max_sim, 2)
                # A broader CV skill ("SQL") is not enough for a specific requirement
                # ("SQL Server Administration"): it can raise a review, never a match.
                req_canon = canonical_skill(t_skill)
                match_sim = max_sim
                if col is not None:
                    specific = [i for i, c in enumerate(c_valid)
                                if not _is_more_general(canonical_skill(c), req_canon)]
                    if len(specific) < len(c_valid):
                        best_i = max(specific, key=lambda i: float(col[i]), default=None)
                        spec_sim = float(col[best_i]) if best_i is not None else 0.0
                        if spec_sim >= SKILL_MATCH_THRESHOLD:
                            best_cv, match_sim = c_valid[best_i], spec_sim
                        else:
                            # only a broader skill is close: at most a review
                            match_sim = min(max_sim, SKILL_MATCH_THRESHOLD - 1e-6)
                # A high score is not proof on its own: a general skill can score
                # high against a specialised requirement ("SQL" vs "Data
                # Warehousing"). Unless the names themselves back it up, the best
                # it can be is a review.
                similarity_only = False
                if best_cv is not None and not _can_confirm_match(canonical_skill(best_cv), req_canon):
                    similarity_only = True
                    match_sim = min(match_sim, SKILL_MATCH_THRESHOLD - 1e-6)
                if match_sim >= SKILL_MATCH_THRESHOLD:
                    matched_req.append(t_skill)
                    if entry is not None:
                        entry.update(status="matched", matched_with=best_cv, method="semantic",
                                     reason=f"'{best_cv}' is semantically close to '{t_skill}' ({max_sim:.2f}).")
                elif match_sim >= SKILL_REVIEW_THRESHOLD:
                    review_req.append(t_skill)
                    if entry is not None:
                        if similarity_only:
                            why = (f"'{best_cv}' is only similar to '{t_skill}' ({max_sim:.2f}) "
                                   f"and the names do not match; needs a human check.")
                        else:
                            why = f"'{best_cv}' is possibly related to '{t_skill}' ({max_sim:.2f}); needs a human check."
                        entry.update(status="review", matched_with=best_cv, method="semantic", reason=why)
                else:
                    still_missing.append(t_skill)
                    if entry is not None:
                        entry["reason"] = (
                            f"No CV skill matches; closest is '{best_cv}' ({max_sim:.2f}), "
                            f"below the {SKILL_REVIEW_THRESHOLD} review threshold."
                            if max_sim > 0
                            else "No CV skill matches this requirement."
                        )
            missing_req = still_missing

    matched_opt = []
    missing_opt = []
    for opt_skill in job_optional_skills:
        opt_clean = clean_text(opt_skill)
        opt_norm = normalize_text(opt_clean)
        if not opt_norm:
            continue
        direct_match = any(
            opt_norm == c_norm or contains_phrase(c_norm, opt_norm)
            for c_norm in candidate_norm
        ) or contains_phrase(full_cv_norm, opt_norm)
        if direct_match:
            matched_opt.append(opt_clean)
        else:
            missing_opt.append(opt_clean)

    total_req = len(job_required_skills)
    matched_req_count = len(matched_req)
    review_req_count = len(review_req)

    base_score = ((matched_req_count + (0.5 * review_req_count)) / total_req) * 100.0 if total_req > 0 else 100.0

    if job_optional_skills:
        opt_ratio = len(matched_opt) / len(job_optional_skills)
        bonus = opt_ratio * 10.0
        final_score = min(100.0, base_score + bonus)
    else:
        final_score = base_score

    return {
        "score": round(final_score, 2),
        "matched_required_skills": matched_req,
        "review_required_skills": review_req,
        "missing_required_skills": missing_req,
        "matched_optional_skills": matched_opt,
        "missing_optional_skills": missing_opt,
        "skill_explanations": list(explanations.values()),
        "details": f"Matched {matched_req_count}/{total_req} required skills ({review_req_count} partial/review)."
    }


# ==========================================
# 4. Evaluation Component: Responsibilities
# ==========================================

def evaluate_responsibilities_match(
    candidate_experience_items,
    candidate_projects,
    job_responsibilities,
    job_required_exp_years=0,
):
    job_responsibilities = to_list(job_responsibilities)
    if not job_responsibilities:
        return {
            "score": 100.0,
            "matched_responsibilities": [],
            "missing_responsibilities": [],
            "details": "No responsibilities specified in job description."
        }

    exp_texts = expand_entry_texts(candidate_experience_items)
    proj_texts = expand_entry_texts(candidate_projects)

    candidate_texts = exp_texts + proj_texts
    if not candidate_texts:
        return {
            "score": 0.0,
            "matched_responsibilities": [],
            "missing_responsibilities": [
                {"responsibility": clean_text(r), "similarity": None}
                for r in job_responsibilities
                if clean_text(r)
            ],
            "details": "Candidate has no experience or projects text for responsibility matching."
        }

    sim_matrix, c_valid, t_valid = compute_similarity_matrix(candidate_texts, job_responsibilities)
    if sim_matrix is None:
        return {
            "score": 0.0,
            "matched_responsibilities": [],
            "missing_responsibilities": [
                {"responsibility": clean_text(r), "similarity": None}
                for r in job_responsibilities
                if clean_text(r)
            ],
            "details": "Could not compute similarity matrix."
        }

    matched_resp = []
    missing_resp = []
    scores = []

    for j, resp in enumerate(t_valid):
        max_sim = float(np.max(sim_matrix[:, j])) if sim_matrix.shape[0] > 0 else 0.0
        scores.append(max_sim)
        if max_sim >= RESPONSIBILITY_THRESHOLD:
            matched_resp.append({"responsibility": resp, "similarity": round(max_sim, 2)})
        else:
            missing_resp.append({"responsibility": resp, "similarity": round(max_sim, 2)})

    avg_sim = float(np.mean(scores)) if scores else 0.0
    raw_score = min(100.0, avg_sim * 100.0)

    # Discount project-only alignment when role requires >=3 years of professional experience
    project_only_multiplier = 0.65 if (not exp_texts and float(job_required_exp_years or 0) >= 3) else 1.0
    final_score = round(raw_score * project_only_multiplier, 2)

    return {
        "score": final_score,
        "matched_responsibilities": matched_resp,
        "missing_responsibilities": missing_resp,
        "details": (
            f"Average semantic responsibility alignment: {round(avg_sim, 2)}"
            + (" (discounted 35% because candidate has only projects and no formal work experience for a Senior role)." if project_only_multiplier < 1.0 else "")
        )
    }


# ==========================================
# 5. Evaluation Component: Experience Years
# ==========================================

def evaluate_experience_years_match(candidate_exp_years, job_required_exp_years, seniority_level="Not Specified"):
    try:
        c_years = float(candidate_exp_years or 0)
    except (ValueError, TypeError):
        c_years = 0.0

    try:
        r_years = float(job_required_exp_years or 0)
    except (ValueError, TypeError):
        r_years = 0.0

    if r_years == 0:
        return {
            "score": 100.0,
            "candidate_years": c_years,
            "required_years": r_years,
            "details": "No minimum experience years required."
        }

    if c_years >= r_years:
        score = 100.0
        details = f"Candidate experience ({c_years} yrs) meets or exceeds requirement ({r_years} yrs)."
    else:
        ratio = c_years / r_years
        score = ratio * 100.0
        details = f"Candidate experience ({c_years} yrs) is below requirement ({r_years} yrs)."

    return {
        "score": round(score, 2),
        "candidate_years": c_years,
        "required_years": r_years,
        "seniority_level": seniority_level,
        "details": details
    }


# ==========================================
# 6. Evaluation Component: Education
# ==========================================

def get_degree_level(degree_text):
    """Degree level of one education line: 1 bachelor, 2 master, 3 doctorate, 0 unknown."""
    norm = normalize_text(degree_text)
    best_lvl = 0
    for deg, lvl in DEGREE_LEVELS.items():
        if contains_phrase(norm, deg):
            best_lvl = max(best_lvl, lvl)
    return max(best_lvl, _compact_degree_level(degree_text), _arabic_degree_level(degree_text))


# An education entry only earns its degree level when the degree is finished.
# These four states are read from the entry's dates and wording.
EDUCATION_COMPLETED = "completed"
EDUCATION_IN_PROGRESS = "in_progress"
EDUCATION_EXPECTED = "expected"
EDUCATION_UNKNOWN = "unknown"

# Word boundaries matter here: a plain substring check would read "now" inside
# "knowledge" and call the degree unfinished.
_EDUCATION_PROGRESS_RE = re.compile(
    r"\b(?:present|current|currently|now|ongoing|to date|till date|in progress|in-progress|"
    r"pursuing|pursued|studying|student)\b|حتى الآن|الحالية|جاري",
    re.I,
)
_EDUCATION_EXPECTED_RE = re.compile(
    r"\b(?:expected|anticipat\w*|graduating|will graduate)\b|متوقع",
    re.I,
)
_EDUCATION_DONE_RE = re.compile(
    r"\b(?:graduated|completed|awarded|obtained)\b|تخرج",
    re.I,
)
_YEAR_RE = re.compile(r"(?:19|20)\d{2}")

_EDUCATION_DATE_KEYS = ("dates", "date", "years", "graduation_date")
_EDUCATION_STATUS_KEYS = ("status", "education_status", "state")
_EDUCATION_IGNORED_KEYS = {
    "dates", "date", "years", "graduation_date", "grade", "institution",
    "status", "education_status", "state",
}


def _education_text(entry):
    """Degree text and status/date text of one education entry (dict or string)."""
    if not isinstance(entry, dict):
        text = clean_text(entry)
        return text, text

    degree = ""
    for key in ("degree", "qualification", "field", "program", "title"):
        degree = clean_text(entry.get(key))
        if degree:
            break
    extra = " ".join(
        clean_text(entry.get(key))
        for key in _EDUCATION_DATE_KEYS + _EDUCATION_STATUS_KEYS
        if clean_text(entry.get(key))
    )
    if not degree:
        degree = clean_text({
            k: v for k, v in entry.items() if str(k).lower() not in _EDUCATION_IGNORED_KEYS
        })
    return degree, extra


def education_status(entry, today=None):
    """
    Status of one education entry: completed, in_progress, expected or unknown.

    "BSc Computer Science, 2021 - Present" is in progress and "BSc, 2018 - 2022"
    is completed. An entry with no dates is unknown: nothing on it says the degree
    is unfinished, so it keeps the credit it always had.
    """
    today = today or date.today()
    degree, extra = _education_text(entry)
    blob = f"{degree} {extra}".strip()
    if not blob:
        return EDUCATION_UNKNOWN

    if _EDUCATION_EXPECTED_RE.search(blob):
        return EDUCATION_EXPECTED
    if _EDUCATION_PROGRESS_RE.search(blob):
        return EDUCATION_IN_PROGRESS
    if _EDUCATION_DONE_RE.search(blob):
        return EDUCATION_COMPLETED

    years = [int(y) for y in _YEAR_RE.findall(blob)]
    if not years:
        return EDUCATION_UNKNOWN
    if max(years) > today.year:
        return EDUCATION_EXPECTED
    return EDUCATION_COMPLETED


def earned_degree_level(entry):
    """Degree level an entry confirms: 0 unless the degree is finished.

    Unknown status is not confirmed either: nothing on the line says the degree
    was awarded, so it earns no level. Its credit is decided by
    degree_credit_for_entry(), which gives it half of the named degree.
    """
    if education_status(entry) != EDUCATION_COMPLETED:
        return 0
    degree, _ = _education_text(entry)
    return get_degree_level(degree)


def _degree_level_score(level, required_level):
    """Degree credit for a confirmed level. The scoring map itself is unchanged."""
    if required_level == 0 or level >= required_level:
        return 100.0
    if level == required_level - 1:
        return 75.0
    return 50.0


def degree_credit_for_entry(entry, required_level):
    """
    Degree credit one education entry earns for a requirement of `required_level`.

    completed     -> the credit of the degree it names
    in progress   -> the credit of no degree, because nothing was awarded yet
    expected      -> the credit of no degree, same reason
    unknown       -> halfway between the degree it names and no degree at all:
                     not confirmed as finished, not rejected either
    """
    named = get_degree_level(_education_text(entry)[0])
    status = education_status(entry)
    if status == EDUCATION_COMPLETED:
        return _degree_level_score(named, required_level)
    if status in (EDUCATION_IN_PROGRESS, EDUCATION_EXPECTED):
        return _degree_level_score(0, required_level)
    return round(
        (_degree_level_score(named, required_level) + _degree_level_score(0, required_level)) / 2.0,
        2,
    )


def _education_status_summary(entries):
    """Status of the highest degree named on the CV."""
    best_level = -1
    best_status = EDUCATION_UNKNOWN
    for entry in to_list(entries):
        level = get_degree_level(_education_text(entry)[0])
        status = education_status(entry)
        if level > best_level or (level == best_level and level > 0 and status == EDUCATION_COMPLETED):
            best_level, best_status = level, status
    return best_status


def evaluate_education_match(candidate_education, job_education_reqs):
    candidate_education = to_list(candidate_education)
    job_education_reqs = to_list(job_education_reqs)

    c_texts = [clean_text(e) for e in candidate_education if clean_text(e)]
    # The dates that say whether a degree is finished are dropped by clean_text,
    # so the level is read from the entry itself.
    c_max_degree = max([earned_degree_level(e) for e in candidate_education] + [0])
    c_named_degree = max([get_degree_level(_education_text(e)[0]) for e in candidate_education] + [0])
    c_status = _education_status_summary(candidate_education)
    c_uncertain = any(education_status(e) == EDUCATION_UNKNOWN for e in candidate_education)

    if not job_education_reqs:
        return {
            "score": 100.0,
            "detected_candidate_degree_level": c_max_degree,
            "named_degree_level": c_named_degree,
            "candidate_education_status": c_status,
            "candidate_education_uncertain": c_uncertain,
            "details": "No explicit education requirements specified in job description."
        }

    if not candidate_education:
        return {
            "score": 50.0,
            "detected_candidate_degree_level": 0,
            "named_degree_level": 0,
            "candidate_education_status": EDUCATION_UNKNOWN,
            "candidate_education_uncertain": False,
            "details": "No education details found on candidate CV."
        }

    j_texts = [clean_text(e) for e in job_education_reqs if clean_text(e)]
    j_max_degree = max([get_degree_level(t) for t in j_texts] + [0])

    degree_score = max(
        [degree_credit_for_entry(e, j_max_degree) for e in candidate_education] + [0.0]
    )

    sim_score = best_semantic_match(c_texts, j_texts)
    field_score = min(100.0, sim_score * 100.0)
    final_score = (degree_score * 0.6) + (field_score * 0.4)

    return {
        "score": round(final_score, 2),
        "detected_candidate_degree_level": c_max_degree,
        "named_degree_level": c_named_degree,
        "candidate_education_status": c_status,
        "candidate_education_uncertain": c_uncertain,
        "degree_level_match_score": degree_score,
        "field_match_score": round(field_score, 2),
        "details": (
            f"Degree level match: {degree_score}%, Field match: {round(field_score, 2)}%"
            + (
                " Degree status unknown (no dates on the education line): half credit"
                " between the degree it names and no degree."
                if c_uncertain
                else ""
            )
        )
    }


# ==========================================
# 7. Main Function: match_cv_to_job
# ==========================================

def _to_float(value):
    try:
        return float(value)
    except (ValueError, TypeError):
        return 0.0


def relevance_gate(skills_score, responsibilities_score, has_skills=True, has_responsibilities=True):
    """Return (relevance, gate) for the experience and education parts.

    Relevance is the weighted average of the axes that have requirements.
    With neither axis to check there is nothing to judge, so the gate is open.
    """
    parts = []
    if has_skills:
        parts.append((float(skills_score), WEIGHTS["skills"]))
    if has_responsibilities:
        parts.append((float(responsibilities_score), WEIGHTS["responsibilities"]))
    if not parts:
        return 100.0, 1.0
    relevance = sum(v * w for v, w in parts) / sum(w for _, w in parts)
    gate = min(1.0, max(0.0, relevance / RELEVANCE_FULL_CREDIT)) ** 2
    return round(relevance, 2), round(gate, 4)


def explain_score(sub_scores, gate, overall_score, relevance, seniority_warning=None, covered=None):
    """
    Show how the overall score is built, without changing it.

    Each axis gives points = score * weight / total weight, and experience and
    education are multiplied by the relevance gate first. The points add up to
    the overall score (up to rounding), so a reader can follow the arithmetic.
    Also lists the plain reasons why the score is not higher.
    """
    total_weight = sum(WEIGHTS.values())
    axes = {}
    for axis, weight in WEIGHTS.items():
        multiplier = gate if axis in ("experience", "education") else 1.0
        points = sub_scores[axis] * weight * multiplier / total_weight
        axes[axis] = {
            "score": sub_scores[axis],
            "weight_percent": weight,
            "gate_multiplier": round(multiplier, 4),
            "points": round(points, 2),
            "max_points": round(weight / total_weight * 100, 2),
        }
    reasons = []
    if relevance < RELEVANCE_FULL_CREDIT:
        reasons.append(
            f"Relevance is {relevance}, below {RELEVANCE_FULL_CREDIT:g}, so experience and education "
            f"count at {gate * 100:.0f}% of their weight."
        )
    for axis, info in axes.items():
        lost = info["max_points"] - info["points"]
        if lost >= 5:
            reasons.append(f"{axis.capitalize()} gave {info['points']} of {info['max_points']} points.")
    if seniority_warning:
        reasons.append(seniority_warning)
    if covered is not None:
        uncovered = [a for a, ok in covered.items() if not ok]
        if uncovered:
            reasons.append(
                "The job gave no requirements for: " + ", ".join(uncovered) + " (these score a free 100)."
            )
    return {
        "axes": axes,
        "points_total": round(sum(a["points"] for a in axes.values()), 2),
        "overall_score": overall_score,
        "relevance": relevance,
        "gate": gate,
        "reasons_score_is_not_higher": reasons,
    }


def match_cv_to_job(cv_data, job_requirements):
    job_requirements = normalize_job_requirements(job_requirements)
    ai_info = cv_data.get("ai_extracted_info") or {}
    sections = cv_data.get("sections", {})

    cand_skills = ai_info.get("skills") or cv_data.get("skills") or sections.get("skills", [])
    # Soft skills are stored separately by the CV extractor but jobs ask for them as skills.
    cand_skills = to_list(cand_skills) + [
        s for s in to_list(ai_info.get("soft_skills")) if s not in to_list(cand_skills)
    ]
    cand_exp_items = ai_info.get("experience") or ai_info.get("work_experience") or sections.get("experience", [])
    cand_projects = ai_info.get("projects") or sections.get("projects", [])
    cand_edu = ai_info.get("education") or sections.get("education", [])
    full_cv_text = cv_data.get("cleaned_text") or cv_data.get("full_text") or clean_text(sections)

    # Dates first: they are evidence on the CV. The extractor's own figure is used
    # only when no usable employment dates could be read.
    exp_details = compute_experience_years_details(cand_exp_items)
    extractor_years = None
    if ai_info.get("total_experience_years") is not None:
        extractor_years = _to_float(ai_info["total_experience_years"])
    elif cv_data.get("experience_years") is not None:
        extractor_years = _to_float(cv_data["experience_years"])

    exp_notes = []
    if exp_details["years"] > 0:
        cand_years = exp_details["years"]
        exp_source = "dates"
        if exp_details["unreadable_dates"]:
            count = len(exp_details["unreadable_dates"])
            exp_notes.append(
                f"{count} experience entr{'y' if count == 1 else 'ies'} had a date that could not be read"
            )
        if extractor_years is not None and abs(extractor_years - cand_years) >= 1.0:
            exp_notes.append(
                f"the extractor reported {extractor_years:g} years while the dates give "
                f"{cand_years:g}; the dates were used"
            )
    else:
        cand_years = extractor_years if extractor_years and extractor_years > 0 else 0.0
        exp_source = "extractor" if cand_years > 0 else "none"
        if cand_years > 0:
            exp_notes.append("no usable employment dates; the extractor figure was used")
        elif exp_details["entries"]:
            exp_notes.append("no usable employment dates could be read")

    job_req_skills = job_requirements.get("required_skills", [])
    job_opt_skills = job_requirements.get("optional_skills", [])
    job_resp = job_requirements.get("responsibilities", [])
    job_exp_years = job_requirements.get("required_experience_years", 0)
    job_seniority = job_requirements.get("seniority_level", "Not Specified")
    job_edu = job_requirements.get("education_requirements", [])

    skills_res = evaluate_skills_match(cand_skills, job_req_skills, job_opt_skills, full_cv_text=full_cv_text, contact_info=cv_data.get("contact_info"))
    resp_res = evaluate_responsibilities_match(cand_exp_items, cand_projects, job_resp, job_required_exp_years=job_exp_years)
    exp_res = evaluate_experience_years_match(cand_years, job_exp_years, job_seniority)
    exp_res.update(
        experience_years_source=exp_source,
        extractor_years=extractor_years,
        experience_uncertain=bool(exp_notes),
        experience_notes=exp_notes,
    )
    if exp_notes:
        exp_res["details"] = exp_res["details"] + " " + "; ".join(exp_notes) + "."
    edu_res = evaluate_education_match(cand_edu, job_edu)

    sub_scores = {
        "skills": skills_res["score"],
        "responsibilities": resp_res["score"],
        "experience": exp_res["score"],
        "education": edu_res["score"],
    }

    relevance, gate = relevance_gate(
        sub_scores["skills"],
        sub_scores["responsibilities"],
        has_skills=bool(to_list(job_req_skills)),
        has_responsibilities=bool(to_list(job_resp)),
    )
    gated = {"experience", "education"}
    overall_score = sum(
        sub_scores[axis] * WEIGHTS[axis] * (gate if axis in gated else 1.0)
        for axis in WEIGHTS
    ) / sum(WEIGHTS.values())
    overall_score = round(overall_score, 2)

    seniority_warning = None
    if float(job_exp_years or 0) >= 3 and cand_years < (float(job_exp_years) * 0.5):
        seniority_warning = (
            f"Seniority Gap: Role requires {job_exp_years:g}+ years ({job_seniority}), "
            f"while candidate has {cand_years:g} years of professional experience."
        )

    if overall_score >= ACCEPTANCE_THRESHOLD and not seniority_warning:
        fit_level = "Strong Match"
        status = "Accepted for Interview"
    elif overall_score >= 60.0 and not seniority_warning:
        fit_level = "Good Match"
        status = "Potentially Suitable"
    elif overall_score >= 40.0:
        fit_level = "Moderate Match (Junior / Partial Alignment)" if seniority_warning else "Moderate Match"
        status = "Not Accepted (Seniority / Skill Gap)" if seniority_warning else "Needs Review"
    else:
        fit_level = "Low Match"
        status = "Rejected"

    # Share of the score based on job requirements that were actually given.
    # An axis with nothing to check scores a free 100, so it does not count as covered.
    covered = {
        "skills": bool(to_list(job_req_skills)),
        "responsibilities": bool(to_list(job_resp)),
        "experience": _to_float(job_exp_years) > 0,
        "education": bool(to_list(job_edu)),
    }
    coverage = round(sum(WEIGHTS[a] for a, ok in covered.items() if ok) / sum(WEIGHTS.values()) * 100)

    skill_gaps = skills_res.get("missing_required_skills", []) + skills_res.get("review_required_skills", [])
    missing_skills_structured = [{"requirement": s} for s in skill_gaps]

    return {
        "job_title": job_requirements.get("job_title", "Not Specified"),
        "overall_score": overall_score,
        "matching_score": overall_score,
        "evaluation_coverage": f"{coverage}%",
        "fit_level": fit_level,
        "status": status,
        "seniority_warning": seniority_warning,
        "sub_scores": sub_scores,
        "relevance": {"score": relevance, "gate": gate},
        "score_explanation": explain_score(
            sub_scores, gate, overall_score, relevance, seniority_warning, covered
        ),
        "breakdown": {
            "skills": skills_res,
            "responsibilities": resp_res,
            "experience": exp_res,
            "education": edu_res,
        },
        "skill_gaps": skill_gaps,
        "missing_skills": missing_skills_structured,
        "summary": (
            f"Candidate achieved an overall match score of {overall_score}% ({fit_level}). "
            f"Skills: {skills_res['score']}%, Responsibilities: {resp_res['score']}%, "
            f"Experience: {exp_res['score']}%, Education: {edu_res['score']}%."
            + (f" Warning: {seniority_warning}" if seniority_warning else "")
        ),
    }