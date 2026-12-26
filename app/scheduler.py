"""Automatic checks: every day, or on chosen days of the week.

Windows: a Task Scheduler task ("DarcaneCareers", or "DarcaneCareers - <profile folder>" for an extra job profile)
         that catches up when the computer was asleep or off at the scheduled time.
Mac/Linux: one line in your crontab, marked "# darcane-careers" (or "# darcane-careers:<profile folder>").

Both start a small launcher script in the job profile's folder (run_darcane.cmd / run_darcane.sh), which writes
everything it prints to logs/scheduled.log. It runs `run-scheduled`: on a schedule that skips days, each run also
checks the companies of the days skipped since the previous scheduled day, so no company is left out.
"""
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

import paths

TASK_NAME = "DarcaneCareers"
CRON_TAG = "# darcane-careers"
WINDOWS = sys.platform.startswith("win")
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
WIN_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _extra(profile_path):
    """'' for the main profile (DarcaneCareers/profile.yaml), otherwise the extra job profile's folder name."""
    if profile_path is None:
        return ""
    p = Path(profile_path)
    return "" if p.resolve() == paths.default_profile().resolve() else p.parent.name


def task_name(profile_path=None):
    extra = _extra(profile_path)
    return f"{TASK_NAME} - {extra}" if extra else TASK_NAME


def cron_tag(profile_path=None):
    extra = _extra(profile_path)
    return f"{CRON_TAG}:{extra}" if extra else CRON_TAG


def clean_days(days):
    """Sorted weekday numbers (0 = Monday). None or empty means every day."""
    out = sorted({int(d) for d in (days or []) if 0 <= int(d) <= 6})
    return out or list(range(7))


def covered_days(days, weekday):
    """The weekdays a run on `weekday` checks: that day plus the days skipped since the previous scheduled day."""
    days = clean_days(days)
    out = [weekday]
    d = (weekday - 1) % 7
    while d not in days and d != weekday:
        out.insert(0, d)
        d = (d - 1) % 7
    return out


def parse_time(text):
    m = re.fullmatch(r"\s*(\d{1,2})(?::?(\d{2}))?\s*(am|pm)?\s*", str(text or ""), re.I)
    if not m:
        raise ValueError("type a time like 07:30 or 7:30am")
    h, mnt, ampm = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").lower()
    if ampm == "pm" and h < 12:
        h += 12
    if ampm == "am" and h == 12:
        h = 0
    if not (0 <= h <= 23 and 0 <= mnt <= 59):
        raise ValueError("type a time like 07:30 or 7:30am")
    return h, mnt


# --------------------------------------------------------------------------- launcher script in the data folder
def write_launcher(profile_path, days=None):
    data = Path(profile_path).parent
    (data / "logs").mkdir(parents=True, exist_ok=True)
    # honours the Day column of sites.xlsx, and catches up skipped days on a schedule that skips some
    cmd = paths.self_command("--profile", str(profile_path), "run-scheduled", "--days", ",".join(DAY_NAMES[d] for d in clean_days(days)))
    log = data / "logs" / "scheduled.log"
    if WINDOWS:
        path = data / "run_darcane.cmd"
        line = subprocess.list2cmdline(cmd)
        path.write_text(
            "@echo off\r\n"
            "REM Started by the DArcane Careers daily task. Safe to run by hand too.\r\n"
            f'cd /d "{data}"\r\n'
            f'echo ==== %DATE% %TIME% >> "{log}"\r\n'
            f'{line} >> "{log}" 2>&1\r\n', encoding="utf-8")
    else:
        path = data / "run_darcane.sh"
        line = " ".join(shlex.quote(c) for c in cmd)
        path.write_text(
            "#!/bin/sh\n"
            "# Started by the DArcane Careers daily schedule. Safe to run by hand too.\n"
            f"cd {shlex.quote(str(data))} || exit 1\n"
            f"echo \"==== $(date)\" >> {shlex.quote(str(log))}\n"
            f"{line} >> {shlex.quote(str(log))} 2>&1\n", encoding="utf-8")
        path.chmod(0o755)
    return path


# --------------------------------------------------------------------------- Windows: Task Scheduler
def task_xml(launcher, hour, minute, days=None):
    """A daily or weekly task for the current user that catches up after sleep and runs on battery."""
    days = clean_days(days)
    if len(days) == 7:
        when = "<ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay>"
    else:
        when = ("<ScheduleByWeek><WeeksInterval>1</WeeksInterval><DaysOfWeek>"
                + "".join(f"<{WIN_DAYS[d]} />" for d in days) + "</DaysOfWeek></ScheduleByWeek>")
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>DArcane Careers daily run (created by DArcane Careers Setup)</Description></RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>2020-01-01T{hour:02d}:{minute:02d}:00</StartBoundary>
      <Enabled>true</Enabled>
      {when}
    </CalendarTrigger>
  </Triggers>
  <Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable>
    <ExecutionTimeLimit>PT6H</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{escape(str(launcher))}</Command>
      <WorkingDirectory>{escape(str(Path(launcher).parent))}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def _schtasks(*args):
    return subprocess.run(["schtasks", *args], capture_output=True, text=True, check=False, **paths.no_window())


def _win_install(launcher, hour, minute, days=None, name=TASK_NAME):
    fd, xml_path = tempfile.mkstemp(suffix=".xml")
    os.close(fd)
    try:
        Path(xml_path).write_text(task_xml(launcher, hour, minute, days), encoding="utf-16")
        r = _schtasks("/Create", "/TN", name, "/XML", xml_path, "/F")
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout).strip() or "schtasks failed")
    finally:
        os.unlink(xml_path)


def _win_status(name=TASK_NAME):
    r = _schtasks("/Query", "/TN", name, "/FO", "LIST", "/V")
    if r.returncode != 0:
        return None
    nxt = re.search(r"Next Run Time:\s*(.+)", r.stdout)
    return f"on (next run: {nxt.group(1).strip()})" if nxt else "on"


def _win_remove(name=TASK_NAME):
    _schtasks("/Delete", "/TN", name, "/F")


# --------------------------------------------------------------------------- Mac and Linux: crontab
def _crontab_read():
    r = subprocess.run(["crontab", "-l"], capture_output=True, text=True, check=False)
    return r.stdout if r.returncode == 0 else ""


def _crontab_write(text):
    r = subprocess.run(["crontab", "-"], input=text, capture_output=True, text=True, check=False)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or "crontab failed").strip())


def cron_lines(existing, launcher=None, hour=None, minute=None, days=None, tag=CRON_TAG):
    keep = [ln for ln in existing.splitlines() if not ln.rstrip().endswith(tag)]
    if launcher is not None:
        days = clean_days(days)
        dow = "*" if len(days) == 7 else ",".join(str((d + 1) % 7) for d in days)  # cron counts Sunday as 0
        keep.append(f"{minute} {hour} * * {dow} {shlex.quote(str(launcher))} {tag}")
    return "\n".join(keep).strip() + "\n" if keep else ""


def _cron_status(tag=CRON_TAG):
    for ln in _crontab_read().splitlines():
        if ln.rstrip().endswith(tag):
            parts = ln.split()
            when = "daily" if parts[4] == "*" else "on " + ", ".join(DAY_NAMES[(int(x) - 1) % 7] for x in parts[4].split(","))
            return f"on ({when} at {int(parts[1]):02d}:{int(parts[0]):02d})"
    return None


# --------------------------------------------------------------------------- public
def install(profile_path, hour, minute, days=None):
    """Check automatically at hour:minute, every day or on the given weekdays (0 = Monday)."""
    launcher = write_launcher(profile_path, days)
    if WINDOWS:
        _win_install(launcher, hour, minute, days, task_name(profile_path))
    else:
        _crontab_write(cron_lines(_crontab_read(), launcher, hour, minute, days, cron_tag(profile_path)))
    return launcher


def remove(profile_path=None):
    if WINDOWS:
        _win_remove(task_name(profile_path))
    else:
        _crontab_write(cron_lines(_crontab_read(), tag=cron_tag(profile_path)))


def status(profile_path=None):
    try:
        return _win_status(task_name(profile_path)) if WINDOWS else _cron_status(cron_tag(profile_path))
    except FileNotFoundError:  # no schtasks/crontab on this system
        return None


def interactive(io, profile_path):
    io.say("\nDaily automatic run")
    current = status(profile_path)
    io.say(f"  Now: {current or 'off'}")
    if sys.platform == "darwin":
        io.say("  Note: a Mac only runs it if it is awake at that time.")
    want = io.yes("  Run DArcane Careers automatically every day?", default=True)
    if not want:
        if current:
            remove(profile_path)
            io.say("  Daily run switched off.")
        return
    while True:
        try:
            hour, minute = parse_time(io.ask("  At what time? (24-hour, e.g. 07:30)", "07:30"))
            break
        except ValueError as e:
            io.say(f"  {e}")
    try:
        install(profile_path, hour, minute)
        io.say(f"  Done. DArcane Careers will run every day at {hour:02d}:{minute:02d}. "
               "Close Excel before then, or that day's results go to jobs_latest.xlsx.")
    except (RuntimeError, OSError) as e:
        io.say(f"  Could not set up the daily run: {e}")
        io.say("  You can still run DArcane Careers by hand. The user guide shows how to schedule it yourself.")
