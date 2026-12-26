"""Excel in/out: read the sites workbook, write the tracker, and carry your tracking edits across runs."""
import os
import re
import shutil
from geo import place_info
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

STATUSES = ["New", "Interested", "Applied", "Interviewing", "Offer", "Not applying", "Closed"]
# Values used by versions before 0.4: still understood in jobs.xlsx and in the database, and converted on the next run.
LEGACY_STATUS = {"phone screen": "Interviewing", "interview": "Interviewing", "interviews": "Interviewing",
                 "rejected": "Closed", "withdrawn": "Closed", "not a fit": "Not applying"}


def normalize_status(v):
    """Map a Status typed in jobs.xlsx (or stored by an older version) onto the current list. Unknown text is kept as typed."""
    v = ("" if v is None else str(v)).strip()
    if not v:
        return "New"
    if v.lower() in LEGACY_STATUS:
        return LEGACY_STATUS[v.lower()]
    for st in STATUSES:
        if v.lower() == st.lower():
            return st
    return v


# Match = a plain-words reading of the score. Strong needs a high score AND a title that matched AND several skills that matched.
MATCH_STRONG_SCORE, MATCH_STRONG_TITLE, MATCH_STRONG_KEYWORDS, MATCH_POSSIBLE_SCORE = 80, 0.7, 0.5, 55
MATCH_RANK = {"Strong": 0, "Possible": 1, "Low": 2}


def match_label(score, detail="", prof=None):
    """Strong / Possible / Low from the stored score and its 'Why Scored' text ('title 1.00 | keywords 0.50 | ...').
    Thresholds can be overridden in the profile with match_strong_score and match_possible_score; the title and skill
    conditions for Strong are fixed. Without a score the answer is ''."""
    if score is None or score == "":
        return ""
    p = prof or {}
    strong = float(p.get("match_strong_score", MATCH_STRONG_SCORE))
    possible = float(p.get("match_possible_score", MATCH_POSSIBLE_SCORE))
    parts = {k: float(v) for k, v in re.findall(r"(\w+) (\d\.\d+)", detail or "")}
    if parts:
        is_strong = score >= strong and parts.get("title", 0) >= MATCH_STRONG_TITLE and parts.get("keywords", 0) >= MATCH_STRONG_KEYWORDS
    else:                                   # no breakdown stored: the score alone decides
        is_strong = score >= strong
    if is_strong:
        return "Strong"
    return "Possible" if score >= possible else "Low"
ILLEGAL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
HEAD_FILL = PatternFill("solid", fgColor="1F3864")
HEAD_FONT = Font(bold=True, color="FFFFFF")

# (header, db column, width)
JOB_COLS = [
    ("Match", "_match", 10), ("Score", "_score", 7), ("Status", "status", 14), ("Company", "company", 24), ("Title", "title", 48),
    ("Region", "_region", 22), ("Country", "_country", 16), ("State", "_state", 18), ("City", "_city", 18), ("Remote", "_remote", 8), ("Degree", "_degree", 17),
    ("Flags", "_flags", 24), ("View job", "url", 34), ("Posted", "posted", 11), ("First Seen", "first_seen", 11),
    ("Applied Date", "applied_date", 12), ("Follow-up", "followup", 12), ("Contact", "contact", 18), ("Notes", "notes", 40),
    ("Job ID", "id", 20),
    ("Location (raw)", "location", 30), ("Why Scored", "score_detail", 40), ("AI Note", "llm_note", 40),   # hidden, kept for reference
]
HIDDEN_COLS = ("Location (raw)", "Why Scored", "AI Note")
APPLIED_STATUSES = ("Applied", "Interviewing", "Offer")
TRACK_HEADERS = {"Status": "status", "Applied Date": "applied_date", "Follow-up": "followup", "Contact": "contact", "Notes": "notes"}


def clean(v):
    return ILLEGAL.sub("", v) if isinstance(v, str) else v


def put(ws, r, c, v):
    cell = ws.cell(row=r, column=c, value=clean(v))
    if isinstance(v, str) and v.startswith("="):
        cell.data_type = "s"          # never let job text become a formula
    return cell


def as_date_text(v):
    if v is None or v == "":
        return ""
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    return str(v).strip()


# ------------------------------------------------------------------ degree requirement (read from the job description)
_DEG = re.compile(
    r"\b(?:bachelor'?s?|baccalaureate|master'?s\s+(?:degree|in|of)|masters\s+(?:degree|in)|master\s+(?:degree|of)|associate'?s?\s+(?:degree|of)|"
    r"doctorate|ph\.?\s?d\.?|m\.?b\.?a\.?|b\.?sc\.?|m\.?sc\.?|(?:university|college|undergraduate|graduate|post-?graduate|four-year|4-year|two-year|2-year)\s+degree|"
    r"(?:b\.?s\.?|b\.?a\.?|m\.?s\.?)\s*(?:/\s*(?:b\.?a\.?|b\.?s\.?|m\.?s\.?))?\s+degree|degree)\b", re.I)
_DEG_NOISE = re.compile(r"degree\s+(?:of|to which|feedback)|\b\d+\s*degrees?\b|360[-\s]?degree|degrees?\s+(?:celsius|fahrenheit)|"
                        r"(?:high|large|great|good|some|certain|significant|considerable|varying|sufficient|appropriate|reasonable)\s+degree", re.I)
_DEG_NEG = re.compile(r"\bno\s+(?:formal\s+)?(?:college\s+|university\s+)?degree(?:\s+(?:is\s+)?(?:required|necessary|needed|mandatory))?|degree\s+(?:is\s+)?(?:not|n't)\s+(?:required|necessary|needed|mandatory)|"
                      r"without\s+a\s+degree|not\s+require\s+a\s+(?:college\s+|university\s+)?degree|degree\s+isn'?t\s+required|degrees?\s+(?:are|is)\s+not\s+(?:required|necessary)", re.I)
_PREF = re.compile(r"\b(?:preferred|prefer|preferably|a\s+plus|is\s+a\s+plus|nice\s+to\s+have|desirable|desired|ideal|ideally|recommended|suggested|beneficial|"
                   r"advantageous|a\s+bonus|bonus|helpful|an\s+asset|would\s+be\s+(?:great|an\s+advantage|helpful|a\s+plus)|favou?red|good\s+to\s+have|"
                   r"(?:considered\s+)?an\s+advantage)\b", re.I)
_REQ = re.compile(r"\b(?:required|requires?|requirement|must|minimum|mandatory|necessary|essential|need(?:s|ed)?|completed|holds?|holding|possess|"
                  r"basic\s+qualifications?|at\s+least)\b", re.I)
_SEC_PREF = re.compile(r"(?:preferred|desired|desirable)\s+(?:qualifications?|skills?|requirements?|experience|education)|nice[-\s]to[-\s]have|bonus\s+points|"
                       r"good\s+to\s+have|extra\s+credit|what\s+(?:would\s+)?(?:make|sets?)\s+you\s+stand\s+out|great\s+to\s+have|would\s+be\s+a\s+plus", re.I)
_SEC_REQ = re.compile(r"(?:minimum|basic|required|essential|mandatory)\s+(?:qualifications?|requirements?|skills?)|(?:what|things)\s+you(?:'ll|\s+will)?\s+(?:need|bring|have)|"
                      r"qualifications?\s*[:\-]|requirements?\s*[:\-]|must[-\s]have|you\s+(?:have|bring|are)\s*[:\-]", re.I)
_BREAK = re.compile(r"[.;!?](?=\s)|\s[•·▪●■]\s|\s\*\s|\n")


_EQUIV = re.compile(r"\bor\s+(?:the\s+)?(?:equivalent|equivalence|comparable|commensurate)\b|\bequivalent\s+(?:\w+\s+){0,2}?(?:experience|education|combination|qualification|training)|"
                    r"\bin\s+lieu\s+of\b|\bcombination\s+of\s+(?:education|degree|formal)|\band/or\s+(?:equivalent|experience)|\bor\s+(?:\w+\s+){0,2}?experience\b|\bcan\s+substitute|\bmay\s+substitute", re.I)


def degree_requirement(text):
    """Job description -> 'Required', 'Degree/Experience', 'Preferred' or ''.
    'Degree/Experience' = a degree is asked for but experience (or an equivalent) can replace it, e.g. "Bachelor's or equivalent experience".
    Each degree mention is judged from the words around it (back to the last sentence break or section heading, forward to the next break):
    preferred / a plus / desirable / recommended ... or a Preferred-qualifications heading -> Preferred; otherwise Required.
    'Or equivalent experience' does not make a degree Preferred (it is still a stated minimum). 'No degree required' is ignored."""
    t = text or ""
    if not t or not re.search(r"degree|bachelor|master|associate|doctorate|ph\.?d|mba|b\.?sc|m\.?sc", t, re.I):
        return ""
    t = _DEG_NEG.sub(lambda m: " " * len(m.group()), t)      # "no degree required" says nothing about a degree; blank it out (same length keeps positions)
    heads = sorted(m.start() for m in _SEC_PREF.finditer(t)) + sorted(m.start() for m in _SEC_REQ.finditer(t))
    breaks = [m.end() for m in _BREAK.finditer(t)]
    import bisect
    heads.sort()
    found = set()
    for m in _DEG.finditer(t):
        p = m.start()
        if _DEG_NOISE.search(t[max(0, p - 25):m.end() + 25]):
            continue
        i = bisect.bisect_right(breaks, p)
        lo = max(breaks[i - 1] if i else 0, p - 160)
        j = bisect.bisect_right(heads, p)
        if j and heads[j - 1] > lo - 1:          # a section heading inside this stretch starts the clause
            lo = min(lo, heads[j - 1]) if heads[j - 1] >= p - 160 else lo
            lo = max(lo, p - 160) if heads[j - 1] < p - 160 else heads[j - 1]
        hi = breaks[i] if i < len(breaks) else len(t)
        hi = min(hi, m.end() + 140)
        for nxt in _DEG.finditer(t, m.end()):           # another degree named further on has its own wording ("Bachelor's, Master's preferred")
            if nxt.start() >= hi:
                break
            if nxt.start() - m.end() >= 18 and not _DEG_NOISE.search(t[max(0, nxt.start() - 25):nxt.end() + 25]):
                hi = nxt.start()
                break
        clause = t[lo:hi]
        cues = [(abs((c.start() if c.start() >= m.end() else c.end()) - (m.end() if c.start() >= m.end() else p)), 1, "Preferred") for c in _PREF.finditer(t, lo, hi)]
        cues += [(abs((c.start() if c.start() >= m.end() else c.end()) - (m.end() if c.start() >= m.end() else p)), 0, "Required") for c in _REQ.finditer(t, lo, hi)]
        if cues:
            pick = min(cues)[2]                         # the wording closest to the degree decides; a tie goes to Required
            found.add("Degree/Experience" if pick == "Required" and _EQUIV.search(clause) else pick)
        else:
            marks = sorted([(x.start(), "pref") for x in _SEC_PREF.finditer(t)] + [(x.start(), "req") for x in _SEC_REQ.finditer(t)])
            k = next((kind for pos, kind in reversed(marks) if pos <= p), "")
            found.add("Preferred" if k == "pref" else ("Degree/Experience" if _EQUIV.search(clause) else "Required"))
    for v in ("Required", "Degree/Experience", "Preferred"):      # strongest wins
        if v in found:
            return v
    return ""


# ------------------------------------------------------------------ sites workbook
SITE_HEADS = {
    "enabled": {"enabled", "active", "run", "include"},
    "company": {"company", "name", "employer", "organization", "organisation", "site"},
    "url": {"url", "link", "career url", "careers url", "career site", "website", "careers page", "career page"},
    "type": {"type", "ats", "platform", "adapter"},
    "notes": {"notes", "note", "comment", "tags", "category"},
    "group": {"group", "industry", "sector", "batch"},
    "day": {"day", "days", "run day", "run days", "schedule"},
    "families": {"families", "family", "career families", "career family"},
}


def read_sites(path, include_disabled=False):
    """Every sheet with a URL column is read, so you can organise sites by tab/category. Blank URLs are skipped."""
    wb = load_workbook(path, read_only=True, data_only=True)
    out, seen = [], set()
    for ws in wb.worksheets:
        rows = ws.iter_rows(values_only=True)
        header = next(rows, None)
        if not header:
            continue
        idx = {}
        for i, h in enumerate(header):
            key = str(h or "").strip().lower()
            for k, names in SITE_HEADS.items():
                if key in names and k not in idx:
                    idx[k] = i
        if "url" not in idx:
            continue
        for row in rows:
            def g(k):
                i = idx.get(k)
                return row[i] if i is not None and i < len(row) and row[i] is not None else ""
            url = str(g("url")).strip()
            if not url:
                continue
            if not re.match(r"(POST\s+)?https?://", url, re.I):
                url = "https://" + url
            en = str(g("enabled")).strip().lower()
            if en in ("n", "no", "false", "0", "x", "off", "skip") and not include_disabled:
                continue
            if url in seen:
                continue
            seen.add(url)
            company = str(g("company")).strip() or re.sub(r"^www\.", "", re.sub(r"https?://", "", url).split("/")[0])
            out.append({"url": url, "company": company, "type": str(g("type")).strip() or "Auto",
                        "notes": str(g("notes")).strip(), "sheet": ws.title,
                        "group": str(g("group")).strip(), "day": str(g("day")).strip(),
                        "families": str(g("families")).strip()})
    wb.close()
    return out


_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def parse_days(text):
    """'Mon', 'Mon, Thu', 'Weekdays', 'Daily' or blank -> (set of weekday numbers 0=Mon..6=Sun, unknown words).
    Blank or Daily means every day, so a sites list without a Day column behaves exactly as before."""
    words = [w for w in re.split(r"[\s,;/&+]+", (text or "").strip().lower()) if w]
    if not words:
        return set(range(7)), []
    days, bad = set(), []
    for w in words:
        if w in ("daily", "every", "everyday", "day", "all", "and"):
            days |= set(range(7))
        elif w in ("weekday", "weekdays"):
            days |= set(range(5))
        elif w in ("weekend", "weekends"):
            days |= {5, 6}
        elif w[:3] in _DAYS and w[3:] in ("", "s", "day", "days", "sday", "nesday", "rsday", "urday", "ursday", "uesday", "nday"):
            days.add(_DAYS.index(w[:3]))
        else:
            bad.append(w)
    return (days or set(range(7))), bad


def day_matches(text, weekday):
    """True if a site with this Day text is polled on this weekday (0=Monday)."""
    return weekday in parse_days(text)[0]


def write_sites_template(path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Sites"
    heads = ["Enabled", "Company", "URL", "Type", "Notes", "Group", "Day", "Families"]
    ws.append(heads)
    examples = [
        ("Y", "Example - Greenhouse company", "https://boards.greenhouse.io/examplecompany", "Auto", "delete these example rows", "Technology", "Daily", ""),
        ("Y", "Example - Lever company", "https://jobs.lever.co/examplecompany", "Auto", "", "Technology", "Daily", ""),
        ("Y", "Example - Workday company", "https://example.wd5.myworkdayjobs.com/en-US/External", "Auto", "", "Finance", "Mon", ""),
        ("Y", "Example - own careers page", "https://www.example.com/careers", "Auto", "tries JSON-LD, then job links", "Manufacturing", "Tue, Fri", ""),
        ("N", "Example - switched off", "https://jobs.ashbyhq.com/example", "Auto", "Enabled = N skips the row", "", "", ""),
    ]
    for r in examples:
        ws.append(r)
    for c in range(1, 9):
        ws.cell(row=1, column=c).font = HEAD_FONT
        ws.cell(row=1, column=c).fill = HEAD_FILL
    for i, w in enumerate([9, 34, 70, 16, 44, 22, 14, 28], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    dv = DataValidation(type="list", formula1='"Auto,greenhouse,lever,ashby,workday,smartrecruiters,workable,recruitee,oracle_hcm,eightfold,sf_rmk,jsonapi,adecco,phenom,radancy,icims,generic,playwright"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add("D2:D2000")
    dv2 = DataValidation(type="list", formula1='"Y,N"', allow_blank=True)
    ws.add_data_validation(dv2)
    dv2.add("A2:A2000")
    dv3 = DataValidation(type="list", formula1='"Daily,Mon,Tue,Wed,Thu,Fri,Sat,Sun,Weekdays"', allow_blank=True, showErrorMessage=False)
    ws.add_data_validation(dv3)     # pick one, or type several: "Mon, Thu"
    dv3.add("G2:G2000")
    ins = wb.create_sheet("Instructions")
    for line in [
        "Paste one career-page URL per row. Only the URL is required.",
        "Company: optional label (defaults to the domain).",
        "Type: leave as Auto. The tool recognises Greenhouse, Lever, Ashby, Workday, Oracle Cloud HCM, Eightfold, SuccessFactors career sites, SmartRecruiters, Workable and Recruitee",
        "  from the URL or from the page's HTML. Use 'generic' for a plain careers page, 'playwright' for JavaScript-only pages.",
        "Enabled: N (or x) skips a row without deleting it.",
        "Group: any label you like (Finance, Manufacturing, Healthcare ...). Use it with:  python jobhunt.py run --group Finance",
        "Day: when to poll the site: Daily (or blank), Mon ... Sun, several days like 'Mon, Thu', or Weekdays. Used by:  python jobhunt.py run --today",
        "  A site with no Day is polled every day, so you can add Day later, group by group.",
        "Families: optional. Starter employers carry the career family they suit (e.g. Finance and accounting). Leave blank for a general site.",
        "You may add more tabs (e.g. one per category). Any tab with a 'URL' column is read; this Instructions tab is ignored.",
        "After editing, save and close the file, then run the tool. See the 'Sites' tab in jobs.xlsx for per-site health.",
    ]:
        ins.append([line])
    ins.column_dimensions["A"].width = 120
    wb.save(path)


# ------------------------------------------------------------------ tracker
def _display_score(r):
    s = r.get("score")
    if s is None:
        return None
    return round(0.5 * s + 0.5 * r["llm_score"], 1) if r.get("llm_score") is not None else s


def _style_header(ws, ncols):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=1, column=c)
        cell.font, cell.fill = HEAD_FONT, HEAD_FILL
        cell.alignment = Alignment(vertical="center", wrap_text=True)


def import_tracking(path, store):
    """Copy Status / Applied / Follow-up / Contact / Notes you typed in jobs.xlsx back into the database."""
    path = Path(path)
    if not path.exists():
        return 0
    wb = load_workbook(path, read_only=True, data_only=True)
    if "Jobs" not in wb.sheetnames:
        wb.close()
        return 0
    rows = wb["Jobs"].iter_rows(values_only=True)
    header = [str(h or "").strip() for h in next(rows, [])]
    if "Job ID" not in header:
        wb.close()
        return 0
    jid_i = header.index("Job ID")
    cols = {h: header.index(h) for h in TRACK_HEADERS if h in header}
    n = 0
    for row in rows:
        if jid_i >= len(row) or not row[jid_i]:
            continue
        jid = str(row[jid_i])
        cur = store.tracking(jid)
        if cur is None:
            continue
        new = {}
        for h, i in cols.items():
            v = row[i] if i < len(row) else None
            v = as_date_text(v) if h in ("Applied Date", "Follow-up") else ("" if v is None else str(v).strip())
            if h == "Status":
                v = normalize_status(v)
            new[TRACK_HEADERS[h]] = v
        diff = {k: v for k, v in new.items() if (cur.get(k) or "") != v}
        if diff:
            store.set_tracking(jid, diff)
            n += 1
    wb.close()
    store.db.commit()
    return n


def _backup(path, keep=14):
    path = Path(path)
    if not path.exists():
        return
    bdir = path.parent / "backups"
    bdir.mkdir(exist_ok=True)
    shutil.copy2(path, bdir / f"{path.stem}_{datetime.now():%Y%m%d_%H%M%S}{path.suffix}")
    for old in sorted(bdir.glob(f"{path.stem}_*{path.suffix}"))[:-keep]:
        old.unlink(missing_ok=True)


def write_tracker(path, store, sites_cfg, min_score, stale_days=0, match_cfg=None):
    path = Path(path)
    today = date.today()
    for old, new in LEGACY_STATUS.items():                  # versions before 0.4 stored other Status words
        store.db.execute("UPDATE jobs SET status=? WHERE LOWER(status)=?", (new, old))
    # Applied Date is stamped once, the first time a job's Status shows you applied; an existing date is never changed.
    store.db.execute("UPDATE jobs SET applied_date=? WHERE status IN (%s) AND COALESCE(applied_date,'')=''" % ",".join("?" * len(APPLIED_STATUSES)),
                     (today.isoformat(),) + APPLIED_STATUSES)
    store.db.commit()
    rows = store.export_rows(min_score)
    if stale_days:
        cutoff = (today - timedelta(days=stale_days)).isoformat()
        rows = [r for r in rows if r["is_open"] or (r.get("status") not in ("New", "", None)) or (r.get("last_seen") or "") >= cutoff]
    rows.sort(key=lambda r: (-(_display_score(r) or 0), r.get("company") or ""))

    wb = Workbook()
    ws = wb.active
    ws.title = "Jobs"
    ws.append([h for h, _, _ in JOB_COLS])
    _style_header(ws, len(JOB_COLS))
    link_col = [h for h, _, _ in JOB_COLS].index("View job") + 1
    status_col = get_column_letter([h for h, _, _ in JOB_COLS].index("Status") + 1)
    score_col = get_column_letter([h for h, _, _ in JOB_COLS].index("Score") + 1)
    new_cut = (today - timedelta(days=2)).isoformat()
    for r in rows:
        flags = r.get("flags") or ""
        if (r.get("first_seen") or "") >= new_cut and r["status"] in ("New", "", None):
            flags = ("NEW; " + flags).strip("; ")
        if not r["is_open"]:
            flags = (flags + "; CLOSED (no longer listed)").strip("; ")
        pi = place_info(r.get("location"))
        r = dict(r, _score=_display_score(r), _match=match_label(_display_score(r), r.get("score_detail"), match_cfg), _flags=flags, _remote="Y" if r.get("remote") else "",
                 _region=pi["region"], _country=pi["country"], _state=pi["state"], _city=pi["city"],
                 _degree=degree_requirement(r.get("description")))
        ri = ws.max_row + 1
        for ci, (h, key, _) in enumerate(JOB_COLS, 1):
            v = r.get(key)
            if h in ("Applied Date", "Follow-up", "Posted", "First Seen") and v:
                try:
                    d = date.fromisoformat(str(v)[:10])
                    cell = ws.cell(row=ri, column=ci, value=d)
                    cell.number_format = "yyyy-mm-dd"
                    continue
                except ValueError:
                    pass
            cell = put(ws, ri, ci, v if v is not None else "")
            if h == "Status" and not v:
                cell.value = "New"
        url = r.get("url")
        if url:
            ws.cell(row=ri, column=link_col).hyperlink = url
            ws.cell(row=ri, column=link_col).font = Font(color="0563C1", underline="single")
    for ci, (h, _, w) in enumerate(JOB_COLS, 1):
        ws.column_dimensions[get_column_letter(ci)].width = w
        if h in HIDDEN_COLS:
            ws.column_dimensions[get_column_letter(ci)].hidden = True
    last = max(ws.max_row, 2)
    ws.freeze_panes = "F2"
    ws[f"{score_col}1"].comment = Comment("Strong means the title matched and several skills matched.", "DArcane Careers")
    ws.auto_filter.ref = f"A1:{get_column_letter(len(JOB_COLS))}{last}"
    dv = DataValidation(type="list", formula1='"' + ",".join(STATUSES) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"{status_col}2:{status_col}{max(last, 2000)}")
    ws.conditional_formatting.add(f"{score_col}2:{score_col}{last}", ColorScaleRule(start_type="num", start_value=30, start_color="F8696B",
                                                                mid_type="num", mid_value=60, mid_color="FFEB84",
                                                                end_type="num", end_value=85, end_color="63BE7B"))
    for text, color in [("Applied", "BDD7EE"), ("Interviewing", "A9D08E"), ("Offer", "70AD47"),
                        ("Not applying", "D9D9D9"), ("Closed", "D9D9D9"), ("Interested", "FFE699")]:
        ws.conditional_formatting.add(f"{status_col}2:{status_col}{last}", CellIsRule(operator="equal", formula=[f'"{text}"'], fill=PatternFill("solid", bgColor=color)))

    # ---- Sites health sheet
    ss = wb.create_sheet("Sites")
    ss.append(["Company", "URL", "Type set", "Detected", "Last Polled", "Status", "Jobs Listed", "Fails in a row", "Last Error", "Tab"])
    _style_header(ss, 10)
    db_sites = store.site_rows()
    for s in sites_cfg:
        d = db_sites.get(s["url"], {})
        row = [s["company"], s["url"], s["type"], d.get("ats") or "", (d.get("last_polled") or "")[:16], d.get("last_status") or "not polled yet",
               d.get("last_count"), d.get("fail_count"), d.get("last_error") or "", s.get("sheet", "")]
        ri = ss.max_row + 1
        for ci, v in enumerate(row, 1):
            put(ss, ri, ci, v if v is not None else "")
        if d.get("last_status") == "FAILED":
            for ci in range(1, 11):
                ss.cell(row=ri, column=ci).fill = PatternFill("solid", fgColor="F8CBAD")
        elif d.get("ats") == "generic" and d.get("last_count") == 0:
            for ci in range(1, 11):
                ss.cell(row=ri, column=ci).fill = PatternFill("solid", fgColor="FFF2CC")
    for i, w in enumerate([28, 60, 11, 14, 17, 14, 11, 12, 60, 14], 1):
        ss.column_dimensions[get_column_letter(i)].width = w
    ss.freeze_panes = "A2"
    ss.auto_filter.ref = f"A1:J{max(ss.max_row, 2)}"

    # ---- Run log
    rl = wb.create_sheet("Run Log")
    rl.append(["Started", "Finished", "Sites polled", "Sites failed", "Jobs listed", "New jobs", "Closed", "AI-scored", "Note"])
    _style_header(rl, 9)
    for r in store.recent_runs():
        rl.append([r["started"], r["finished"], r["sites_polled"], r["sites_failed"], r["jobs_listed"], r["new_jobs"], r["closed"], r["llm_scored"], r["note"] or ""])
    for i, w in enumerate([20, 20, 12, 12, 12, 10, 8, 10, 50], 1):
        rl.column_dimensions[get_column_letter(i)].width = w

    # ---- save safely (never lose your edits)
    tmp = path.with_name(path.stem + ".tmp" + path.suffix)
    wb.save(tmp)
    try:
        _backup(path)
        os.replace(tmp, path)
        return path, len(rows)
    except PermissionError:
        alt = path.with_name(f"{path.stem}_latest{path.suffix}")       # one stable fallback file, overwritten each run
        try:
            os.replace(tmp, alt)
        except PermissionError:
            alt = path.with_name(f"{path.stem}_{datetime.now():%Y%m%d_%H%M%S}{path.suffix}")
            os.replace(tmp, alt)
        return alt, len(rows)


# ------------------------------------------------------------------ site check report
def write_check_report(path, results):
    """results: list of (site, diagnosis dict). One row per site, worst problems first."""
    order = {"BLOCKED": 0, "RATE LIMITED": 1, "NOT FOUND": 2, "UNREACHABLE": 3, "ERROR": 4, "EMPTY": 5, "WEAK": 6, "PARTIAL": 7, "OK (browser)": 8, "OK": 9}
    colors = {"PARTIAL": "DDEBF7", "WEAK": "FCE4D6", "RATE LIMITED": "FFE699", "OK": "C6E0B4", "OK (browser)": "E2EFDA", "EMPTY": "FFF2CC", "BLOCKED": "F8CBAD", "NOT FOUND": "F4B084",
              "UNREACHABLE": "F4B084", "ERROR": "F4B084"}
    results = sorted(results, key=lambda r: (order.get(r[1]["result"], 9), r[0]["company"].lower()))
    wb = Workbook()
    ws = wb.active
    ws.title = "Site Check"
    heads = ["Result", "Company", "URL", "Detected", "Jobs Found", "What happened", "Suggested fix", "Set Type to",
             "Other platform seen", "Notes", "Tab"]
    ws.append(heads)
    _style_header(ws, len(heads))
    for s, d in results:
        ri = ws.max_row + 1
        row = [d["result"], s["company"], s["url"], d["ats"], d["listed"], d["what"], d["fix"], d["suggest_type"],
               d["unsupported"], " ".join(d["notes"]), s.get("sheet", "")]
        for ci, v in enumerate(row, 1):
            c = put(ws, ri, ci, v)
            c.alignment = Alignment(vertical="top", wrap_text=ci in (6, 7, 10))
        ws.cell(row=ri, column=1).fill = PatternFill("solid", fgColor=colors.get(d["result"], "FFFFFF"))
        ws.cell(row=ri, column=3).hyperlink = s["url"]
        ws.cell(row=ri, column=3).font = Font(color="0563C1", underline="single")
    for i, w in enumerate([14, 26, 50, 13, 10, 60, 60, 13, 22, 40, 12], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(heads))}{max(ws.max_row, 2)}"
    sm = wb.create_sheet("Summary")
    sm.append(["Result", "Sites"])
    _style_header(sm, 2)
    counts = {}
    for _, d in results:
        counts[d["result"]] = counts.get(d["result"], 0) + 1
    for k in sorted(counts, key=lambda k: order.get(k, 9)):
        sm.append([k, counts[k]])
    sm.append(["TOTAL", len(results)])
    sm.column_dimensions["A"].width = 18
    path = Path(path)
    tmp = path.with_name(path.stem + ".tmp" + path.suffix)
    wb.save(tmp)
    try:
        os.replace(tmp, path)
        return path
    except PermissionError:
        alt = path.with_name(f"{path.stem}_{datetime.now():%Y%m%d_%H%M%S}{path.suffix}")
        os.replace(tmp, alt)
        return alt
