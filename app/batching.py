"""Spread the company list over the week, and switch starter employers on or off for a career family.

Everything here works on sites.xlsx (the single source of truth). Each function that writes
  * makes a backup first (sites_YYYYMMDD_HHMMSS.xlsx in a 'backups' folder next to the file),
  * raises SitesFileLocked, changing nothing, if Excel has the file open.
"""
import re
import shutil
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from openpyxl import load_workbook

import xlsxio

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
OFF_WORDS = ("n", "no", "false", "0", "x", "off", "skip")


class SitesFileLocked(Exception):
    """sites.xlsx is open in Excel (or read-only), so it cannot be changed right now."""


# --------------------------------------------------------------------------- families
_FAMILY_ALIASES = {"data-analytics-business-intelligence": "data-analytics-bi",
                   "cybersecurity-information-security": "cybersecurity"}


def family_slug(text):
    """A family's id. 'Finance and accounting' and 'finance-accounting' both give 'finance-accounting', so the Families
    column may hold either the display name or the id used in the preset file names."""
    words = [w for w in re.split(r"[^a-z0-9]+", str(text or "").lower()) if w and w != "and"]
    slug = "-".join(words)
    return _FAMILY_ALIASES.get(slug, slug)


def parse_families(text):
    """The Families cell: names or ids separated by comma, semicolon, slash or pipe. Blank = no family (a general site)."""
    return {family_slug(p) for p in re.split(r"[,;/|]", str(text or "")) if family_slug(p)}


def in_family(site, family):
    return family_slug(family) in parse_families(site.get("families"))


def pick_family_sites(sites, family, weekday):
    """The first check for a career family: every site tagged for that family, plus the general
    (untagged) sites that are scheduled for today. If nothing is tagged for the family, today's batch of all sites."""
    tagged = [s for s in sites if in_family(s, family)]
    general = [s for s in sites if not parse_families(s.get("families")) and xlsxio.day_matches(s.get("day"), weekday)]
    if not tagged:
        general = [s for s in sites if xlsxio.day_matches(s.get("day"), weekday)]
    return tagged + general, len(tagged), len(general)


# --------------------------------------------------------------------------- balancing
def _host(url):
    u = str(url or "").strip()
    u = re.sub(r"^(POST\s+)?", "", u, flags=re.I)
    if not re.match(r"https?://", u, re.I):
        u = "https://" + u
    return urlparse(u).netloc.lower()


def is_workday(site):
    """A Workday career site: Type says so, or the web address' host is (a subdomain of) a Workday domain."""
    if str(site.get("type") or "").lower() == "workday":
        return True
    host = _host(site.get("url")).rsplit("@", 1)[-1].split(":")[0]
    return any(host == d or host.endswith("." + d) for d in ("myworkdayjobs.com", "myworkdaysite.com"))


def balance(sites, days=7):
    """Choose a weekday (0 = Mon) for each site so the load is even.
    Workday career sites are dealt out one per day in turn, so no day gets more than its share of them, and
    sites that share a web host are spread over different days. The result depends only on the order of the input."""
    n = len(sites)
    out = [0] * n
    load = [0] * days
    hostday = {}
    wd = [i for i, s in enumerate(sites) if is_workday(s)]
    for k, i in enumerate(wd):
        d = k % days
        out[i] = d
        load[d] += 1
        hostday[(_host(sites[i].get("url")), d)] = hostday.get((_host(sites[i].get("url")), d), 0) + 1
    rest = sorted((i for i in range(n) if i not in set(wd)), key=lambda i: (_host(sites[i].get("url")), i))
    for i in rest:
        h = _host(sites[i].get("url"))
        d = min(range(days), key=lambda x: (load[x], hostday.get((h, x), 0), x))
        out[i] = d
        load[d] += 1
        hostday[(h, d)] = hostday.get((h, d), 0) + 1
    return out


def balance_rows(rows, url_key="URL", type_key="Type", day_key="Day"):
    """Fill the Day of each CSV-style row (dicts) with Mon..Sun, evenly. Used to ship a pre-batched starter list."""
    sites = [{"url": r.get(url_key), "type": r.get(type_key)} for r in rows]
    for r, d in zip(rows, balance(sites)):
        r[day_key] = DAYS[d]
    return rows


# --------------------------------------------------------------------------- reading and writing sites.xlsx
def _index(ws):
    idx = {}
    header = [str(c.value or "").strip().lower() for c in ws[1]] if ws.max_row else []
    for i, h in enumerate(header):
        for k, names in xlsxio.SITE_HEADS.items():
            if h in names and k not in idx:
                idx[k] = i
    return idx, len(header)


def _check_writable(path):
    try:
        with open(path, "r+b"):
            pass
    except PermissionError as e:
        raise SitesFileLocked(str(path)) from e


def backup_file(path, backups_dir=None):
    path = Path(path)
    bdir = Path(backups_dir) if backups_dir else path.parent / "backups"
    bdir.mkdir(parents=True, exist_ok=True)
    dest = bdir / f"{path.stem}_{datetime.now():%Y%m%d_%H%M%S}{path.suffix}"
    shutil.copy2(path, dest)
    return dest


def _save(wb, path):
    try:
        wb.save(path)
    except PermissionError as e:
        raise SitesFileLocked(str(path)) from e


def _site_rows(wb):
    """[(sheet, row number, index, cell values as a dict)] for every row that has a URL."""
    out = []
    for ws in wb.worksheets:
        idx, ncols = _index(ws)
        if "url" not in idx:
            continue
        for r in range(2, ws.max_row + 1):
            url = ws.cell(row=r, column=idx["url"] + 1).value
            if url in (None, ""):
                continue
            vals = {k: ("" if ws.cell(row=r, column=i + 1).value is None else str(ws.cell(row=r, column=i + 1).value).strip())
                    for k, i in idx.items()}
            out.append((ws, r, idx, vals))
    return out


def _enabled(vals):
    return vals.get("enabled", "").lower() not in OFF_WORDS


def auto_balance_days(sites_path, backups_dir=None):
    """Reassign the Day column of every switched-on site, evenly over Mon..Sun (Workday sites dealt out in turn).
    Switched-off rows keep their Day. Returns {'sites', 'per_day', 'workday_per_day', 'backup'}."""
    sites_path = Path(sites_path)
    _check_writable(sites_path)
    backup = backup_file(sites_path, backups_dir)
    wb = load_workbook(sites_path)
    rows = [r for r in _site_rows(wb) if _enabled(r[3])]
    days = balance([{"url": v.get("url"), "type": v.get("type")} for _, _, _, v in rows])
    for (ws, r, idx, vals), d in zip(rows, days):
        if "day" not in idx:                       # no Day column on this tab yet: add one at the end
            col = _index(ws)[1] + 1
            ws.cell(row=1, column=col, value="Day")
            ws.cell(row=1, column=col).font = xlsxio.HEAD_FONT
            ws.cell(row=1, column=col).fill = xlsxio.HEAD_FILL
            idx["day"] = col - 1
        ws.cell(row=r, column=idx["day"] + 1, value=DAYS[d])
    _save(wb, sites_path)
    per = {x: 0 for x in DAYS}
    wper = {x: 0 for x in DAYS}
    for (_, _, _, v), d in zip(rows, days):
        per[DAYS[d]] += 1
        if is_workday({"url": v.get("url"), "type": v.get("type")}):
            wper[DAYS[d]] += 1
    return {"sites": len(rows), "per_day": per, "workday_per_day": wper, "backup": str(backup)}


def apply_family(sites_path, family, backups_dir=None, pause_others=False):
    """After the user picks a career family: make sure the starter employers tagged for it are switched on.
    With pause_others=True, starter employers tagged only for other families are paused (Enabled = N) as well.
    Rows with a blank Families cell (general sites) are never touched. With family None or '' nothing changes.
    Returns {'enabled', 'paused', 'general', 'backup'}; 'enabled' counts the tagged rows that are on afterwards."""
    slug = family_slug(family)
    if not slug:
        return {"enabled": 0, "paused": 0, "general": 0, "backup": ""}
    sites_path = Path(sites_path)
    _check_writable(sites_path)
    backup = backup_file(sites_path, backups_dir)
    wb = load_workbook(sites_path)
    on = off = gen = 0
    for ws, r, idx, vals in _site_rows(wb):
        fams = parse_families(vals.get("families"))
        if not fams:
            gen += 1
            continue
        if "enabled" not in idx:
            continue
        if slug in fams:
            ws.cell(row=r, column=idx["enabled"] + 1, value="Y")
            on += 1
        elif pause_others:
            ws.cell(row=r, column=idx["enabled"] + 1, value="N")
            off += 1
    _save(wb, sites_path)
    return {"enabled": on, "paused": off, "general": gen, "backup": str(backup)}
