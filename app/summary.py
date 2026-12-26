"""What the daily window shows: when the last check finished, and what is waiting in jobs.xlsx.

The runner writes last_run.json (in the data folder, next to profile.yaml) when a check starts and when it ends.
daily_summary() reads that file plus jobs.xlsx and returns plain numbers and rows, so the window does not
have to know anything about scoring or the workbook layout.
"""
import json
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

import xlsxio

LAST_RUN = "last_run.json"
RUNNING_STALE_HOURS = 14          # a 'running' mark older than this is treated as an interrupted check


def _now():
    return datetime.now().replace(microsecond=0)


def _path(root):
    return Path(root) / LAST_RUN


def _write(root, data):
    p = _path(root)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, p)


def start_run(root, mode=""):
    """Mark a check as running. Does not touch the previous finished result (kept under 'previous')."""
    prev = read_last_run(root) or {}
    keep = prev.get("previous") if prev.get("state") == "running" else (prev if prev.get("state") == "finished" else prev.get("previous"))
    _write(root, {"state": "running", "started": _now().isoformat(), "mode": mode, "previous": keep})


def finish_run(root, sites_checked=0, sites_skipped=0, new_jobs=0, tracker="", note=""):
    prev = read_last_run(root) or {}
    _write(root, {"state": "finished", "started": prev.get("started") or _now().isoformat(), "finished": _now().isoformat(),
                  "mode": prev.get("mode", ""), "sites_checked": int(sites_checked), "sites_skipped": int(sites_skipped),
                  "new_jobs": int(new_jobs), "tracker": str(tracker), "note": note})


def fail_run(root, error=""):
    prev = read_last_run(root) or {}
    _write(root, {"state": "failed", "started": prev.get("started") or _now().isoformat(), "failed": _now().isoformat(),
                  "error": str(error)[:300], "previous": prev.get("previous") if prev.get("state") == "running" else prev or None})


def read_last_run(root):
    try:
        return json.loads(_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _finished_of(lr):
    """The most recent finished check described by a last_run record (the record itself, or the one before it)."""
    if not lr:
        return None
    if lr.get("state") == "finished":
        return lr
    return _finished_of(lr.get("previous"))


def _jobs_file(path):
    """jobs.xlsx, or jobs_latest.xlsx if that is newer (a run saves there when Excel had the main file open)."""
    path = Path(path)
    alt = path.with_name(f"{path.stem}_latest{path.suffix}")
    cands = [p for p in (path, alt) if p.exists()]
    return max(cands, key=lambda p: p.stat().st_mtime) if cands else None


def _read_rows(file):
    """Rows of the Jobs sheet as dicts keyed by header. Falls back to a temporary copy if Excel holds the file."""
    def go(p):
        wb = load_workbook(p, read_only=True, data_only=True)
        try:
            if "Jobs" not in wb.sheetnames:
                return []
            it = wb["Jobs"].iter_rows(values_only=True)
            head = [str(h or "").strip() for h in next(it, [])]
            return [dict(zip(head, row)) for row in it if any(v not in (None, "") for v in row)]
        finally:
            wb.close()
    try:
        return go(file), False
    except PermissionError:
        try:
            with tempfile.TemporaryDirectory() as td:
                tmp = Path(td) / "jobs.xlsx"
                shutil.copy2(file, tmp)
                return go(tmp), False
        except (PermissionError, OSError):
            return [], True


def daily_summary(jobs_path, root=None, limit=10, now=None):
    """Everything the daily window needs.

    last_finished   ISO text or None            running  True while a check is running (or looks interrupted: 'interrupted')
    days_ago        whole calendar days since the last finished check (None if none)
    new_count       jobs whose Status is New (or blank) and that are still listed
    strong_count    of those, how many have Match = Strong
    from_last_check new jobs found by the last finished check
    sites_skipped   sites the last check could not read
    rows            up to `limit` of the New jobs, Strong first: {match, title, company, status, url}
    locked          True if jobs.xlsx could not be read because Excel has it open
    """
    now = now or _now()
    out = {"last_finished": None, "days_ago": None, "running": False, "interrupted": False, "failed": False,
           "new_count": 0, "strong_count": 0, "from_last_check": 0, "sites_checked": 0, "sites_skipped": 0,
           "rows": [], "locked": False, "has_jobs_file": False}
    lr = read_last_run(root) if root else None
    if lr:
        if lr.get("state") == "running":
            try:
                age = (now - datetime.fromisoformat(lr["started"])).total_seconds() / 3600
            except (KeyError, ValueError):
                age = 0
            out["running"] = age < RUNNING_STALE_HOURS
            out["interrupted"] = not out["running"]
        out["failed"] = lr.get("state") == "failed"
        fin = _finished_of(lr)
        if fin:
            out["last_finished"] = fin.get("finished")
            out["from_last_check"] = fin.get("new_jobs", 0)
            out["sites_checked"] = fin.get("sites_checked", 0)
            out["sites_skipped"] = fin.get("sites_skipped", 0)
            try:
                out["days_ago"] = (now.date() - datetime.fromisoformat(fin["finished"]).date()).days
            except (KeyError, ValueError):
                pass
    f = _jobs_file(jobs_path)
    if not f:
        return out
    out["has_jobs_file"] = True
    data, locked = _read_rows(f)
    out["locked"] = locked
    keep = []
    for r in data:
        if "CLOSED" in str(r.get("Flags") or ""):
            continue
        if xlsxio.normalize_status(r.get("Status")) != "New":
            continue
        score = r.get("Score")
        match = r.get("Match") or (xlsxio.match_label(score) if isinstance(score, (int, float)) else "")
        keep.append({"match": match, "title": r.get("Title") or "", "company": r.get("Company") or "", "status": "New",
                     "url": r.get("View job") or r.get("Link") or "", "_score": score if isinstance(score, (int, float)) else 0})
    keep.sort(key=lambda r: (xlsxio.MATCH_RANK.get(r["match"], 3), -r["_score"], r["company"]))
    out["new_count"] = len(keep)
    out["strong_count"] = sum(1 for r in keep if r["match"] == "Strong")
    out["rows"] = [{k: v for k, v in r.items() if k != "_score"} for r in keep[:limit]]
    return out
