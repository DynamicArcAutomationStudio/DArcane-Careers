"""The DArcane Careers window (Windows, Mac and Linux, using Tk, which comes with Python).

Two surfaces:
  - Setup, four steps: Role, Job Match, Location, Scheduling. A first launch goes here.
  - Home: when the last check finished, how many jobs are marked New, the best of them, and buttons to open
    the job list, check again, change what you look for, or edit the company list. Every later launch goes here.
Settings are written only by the two buttons on the last step. The previous settings file is backed up first.
Start the text version instead with:  darcane setup --text
"""
import os
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
import traceback
import unicodedata
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import paths
import profiles
import setup_wizard as sw

TEXT = "#1F1F1F"      # headings and body text
RED = "#A4161A"       # only for a blocking problem
BLUE = "#1A4FA0"      # only for something you can click
GREY = "#5F6368"      # the one sentence under each heading, and hints
PURPLE = "#430148"    # the logo's purple
SIDE_BG = "#FAFAFA"
SEL_BG = "#F3E6F6"    # the current step, and a chip that is on
CHIP_LINE = "#B48BC4"
CARD_BG = "#FFFFFF"
NOTE_BG = "#F4EEF7"   # the information box on the last step and the "a check is running" banner
WARN_BG = "#FDF1D6"   # the "last check was N days ago" banner

HOME_ROWS = 50  # jobs marked New shown on Home
ROLE_KEY = "setup_role"  # Setup only: the role file last picked, so a return visit shows it. The checker ignores it.
SCHEDULE_KEY = "setup_schedule"  # Setup only: the automatic check's days and time, shown again next time. Ignored by the checker.
OPEN_WORDS = ("worldwide", "anywhere")  # in locations_ok: a job with no country limit gets a full location match
EXTRA_FIELDS = [sw.Field("unrestricted_hints", "list", "Words that mean no country limit", "")]
DIFF_FIELDS = [f for _, _, fs in sw.SECTIONS for f in fs] + EXTRA_FIELDS
FIELD = {".".join(f.key): f for f in DIFF_FIELDS}
GUIDE_URL = "https://github.com/DynamicArcAutomationStudio/DArcane-Careers/blob/main/docs/user-guide.md"
REPO_URL = "https://github.com/DynamicArcAutomationStudio/DArcane-Careers"
EXCEL_SENTENCE = ("The check reads company career pages and can take a few hours. You can keep using the computer. "
                  "Close the job list in Excel before it finishes, or that day's rows cannot be saved.")
NO_COUNTRIES = "No countries included yet. Include at least one, or include jobs with no country limit."


# --------------------------------------------------------------------------- helpers without any window
def can_open():
    """True if this computer can show the window."""
    if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return False
    try:
        r = tk.Tk()
        r.withdraw()
        r.destroy()
        return True
    except tk.TclError:
        return False


def _sort_key(name):
    return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()


def country_groups():
    """{region: [countries]} for every country DArcane Careers recognises in job locations, from geo.py."""
    import geo
    groups = {r: list(cs) for r, cs in geo.region_countries().items()}
    placed = {c for cs in groups.values() for c in cs}
    rest = [c for c in geo.GEO if c not in placed]
    if rest:
        groups["Other"] = rest
    return {r: sorted(cs, key=_sort_key) for r, cs in groups.items() if cs}


def known_countries(values):
    """-> (countries in DArcane Careers' own spelling, names it does not recognise)."""
    good, bad = [], []
    for v in values or []:
        c = sw.canonical_country(str(v))
        if c:
            if c not in good:
                good.append(c)
        elif str(v).strip():
            bad.append(str(v))
    return good, bad


def clean_list(values):
    """Tidy each entry and drop blanks and repeats (case does not matter)."""
    out, seen = [], set()
    for v in values:
        item = sw.clean_item(v)
        if item and item.lower() not in seen:
            seen.add(item.lower())
            out.append(item)
    return out


def _plain(value):
    """A setting as plain Python, for comparing: lists of text (order and capitals don't matter), or the value itself."""
    if isinstance(value, (list, tuple)):
        return sorted(str(x).strip().lower() for x in value)
    if hasattr(value, "items"):
        return {str(k): _plain(v) for k, v in value.items()}
    return value


def catalog():
    """The roles, grouped by family: presetlib.load_catalog() on the installed presets folder."""
    import presetlib
    return presetlib.load_catalog(paths.resource("profiles", "presets"))


def role_file(cat, stem):
    """The role file with this name (without .json), or None."""
    for fam in cat["families"]:
        for role in fam["roles"]:
            if Path(role["file"]).stem == stem:
                return Path(role["file"])
    if cat["custom"] and Path(cat["custom"]["file"]).stem == stem:
        return Path(cat["custom"]["file"])
    return None


def saved_role(prof, cat):
    """The role a profile was made from: the one Setup recorded, otherwise the closest role by job titles
    (at least half the titles in common), otherwise None."""
    stem = str(prof.get(ROLE_KEY) or "") if hasattr(prof, "get") else ""
    if stem and role_file(cat, stem):
        return role_file(cat, stem)
    import presetlib
    mine = {str(t).lower() for t in (prof.get("target_titles") or [])}
    if not mine:
        return None
    best, best_share = None, 0.0
    for fam in cat["families"]:
        for role in fam["roles"]:
            theirs = {str(t).lower() for t in presetlib.read_preset(role["file"])["values"].get("target_titles") or []}
            share = len(mine & theirs) / max(1, len(mine | theirs))
            if share > best_share:
                best, best_share = Path(role["file"]), share
    return best if best_share >= 0.5 else None


def family_of(cat, file):
    """(family id, family name) of a role file, or (None, None) for Custom or an unknown file."""
    for fam in cat["families"]:
        if any(Path(r["file"]) == Path(file) for r in fam["roles"]):
            return fam["id"], fam["name"]
    return None, None


def finished_text(iso):
    """'Saturday, December 26, 2026, 7:42 AM' from an ISO time, or the text as it is if it can't be read."""
    try:
        t = datetime.fromisoformat(str(iso))
    except ValueError:
        return str(iso)
    hour = t.strftime("%I").lstrip("0") or "12"
    return f"{t:%A}, {t:%B} {t.day}, {t.year}, {hour}:{t:%M} {t:%p}"


def _log_without_console(data_dir):
    """The windowed Windows app has no console: keep anything printed in logs/setup.log for bug reports."""
    if sys.stdout is not None:
        return None
    log = Path(data_dir) / "logs" / "setup.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    fh = open(log, "a", encoding="utf-8", buffering=1)  # noqa: SIM115 - stays open while the window runs
    sys.stdout = sys.stderr = fh
    return log


def autowrap(label, margin=4):
    """Make a label wrap its text at whatever width it is given (it must be stretched by grid or pack)."""
    label.bind("<Configure>", lambda e: label.configure(wraplength=max(80, e.width - margin)))
    return label


# --------------------------------------------------------------------------- building blocks
class ScrollFrame(ttk.Frame):
    """A frame with a vertical scroll bar. Put widgets in .inner."""

    def __init__(self, parent, height=200):
        super().__init__(parent)
        bg = ttk.Style().lookup("TFrame", "background") or "#F0F0F0"
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0, height=height, background=bg)
        bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        self.inner.scroll_owner = self
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        self.canvas.configure(yscrollcommand=bar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        bar.grid(row=0, column=1, sticky="ns")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.canvas.scroll_owner = self

    def scroll(self, steps):
        if self.canvas.yview() != (0.0, 1.0):
            self.canvas.yview_scroll(steps, "units")

    def show(self, widget):
        """Scroll so that widget (inside .inner) is visible."""
        self.update_idletasks()
        top, height = widget.winfo_rooty() - self.inner.winfo_rooty(), max(1, self.inner.winfo_height())
        view = self.canvas.winfo_height()
        first, last = self.canvas.yview()
        if top < first * height or top + widget.winfo_height() > last * height:
            self.canvas.yview_moveto(max(0.0, (top - view / 3) / height))


def link(parent, text, command, **kw):
    """Blue underlined text that does something when clicked (blue is kept for clickable things)."""
    lab = ttk.Label(parent, text=text, style="Link.TLabel", cursor="hand2", **kw)
    lab.bind("<Button-1>", lambda e: command())
    lab.bind("<Return>", lambda e: command())
    return lab


class Fold(ttk.Frame):
    """A link that shows or hides the section under it, closed to start with."""

    def __init__(self, parent, title, on_open=None):
        super().__init__(parent)
        self.title, self.opened, self.on_open = title, False, on_open
        self.columnconfigure(0, weight=1)
        self.toggle = link(self, "", self.flip)
        self.toggle.grid(row=0, column=0, sticky="w")
        self.body = ttk.Frame(self)
        self.body.columnconfigure(0, weight=1)
        self._label()

    def _label(self):
        self.toggle.configure(text=("Hide: " if self.opened else "") + self.title)

    def flip(self):
        self.opened = not self.opened
        if self.opened:
            self.body.grid(row=1, column=0, sticky="ew", pady=(8, 0))
            if self.on_open:
                self.on_open(self)
        else:
            self.body.grid_remove()
        self._label()


class Flow(tk.Frame):
    """Lays its children out left to right and wraps them onto new lines, like words in a sentence."""

    def __init__(self, parent, gap=6):
        super().__init__(parent, background=parent.winfo_toplevel().app.page_bg, borderwidth=0)
        self.gap, self.items, self._width = gap, [], 0
        self.bind("<Configure>", lambda e: self.layout(e.width))

    def set_items(self, widgets):
        for w in self.items:
            if w not in widgets and w.winfo_exists():
                w.place_forget()
        self.items = list(widgets)
        self.layout(self.winfo_width(), force=True)

    def layout(self, width, force=False):
        if width <= 1:
            width = self.master.winfo_width() or 600
        if width == self._width and not force:
            return
        self._width = width
        x = y = line = 0
        for w in self.items:
            cw, ch = w.winfo_reqwidth(), w.winfo_reqheight()
            if x and x + cw > width:
                x, y = 0, y + line + self.gap
                line = 0
            w.place(x=x, y=y)
            x += cw + self.gap
            line = max(line, ch)
        height = (y + line) if self.items else 1
        if int(self.cget("height")) != height:
            self.configure(height=height)


class ChipList(ttk.Frame):
    """A list shown as chips. A chip that is on is used; click it to turn it off (it is kept, but not used).
    An optional box adds more: paste a list separated by commas, semicolons or lines."""

    def __init__(self, app, parent, label, hint, on, off=(), limit=None, can_add=True):
        super().__init__(parent)
        self.app, self.limit, self.expanded = app, limit, False
        self.columnconfigure(0, weight=1)
        head = ttk.Frame(self)
        head.grid(row=0, column=0, sticky="ew")
        ttk.Label(head, text=label, style="Bold.TLabel").pack(side="left")
        ttk.Button(head, text="Deselect all", style="Small.TButton", command=lambda: self.set_all(False)).pack(side="right")
        ttk.Button(head, text="Select all", style="Small.TButton", command=lambda: self.set_all(True)).pack(side="right", padx=6)
        if hint:
            autowrap(ttk.Label(self, text=hint, style="Note.TLabel", justify="left")).grid(row=1, column=0, sticky="ew")
        self.flow = Flow(self)
        self.flow.grid(row=2, column=0, sticky="ew", pady=(6, 2))
        self.more = link(self, "", self._toggle_all)
        self.more.grid(row=3, column=0, sticky="w")
        self.items = []  # [text, on, chip widget]
        for t in clean_list(on):
            self.items.append([t, True, None])
        have = {t.lower() for t, _, _ in self.items}
        for t in clean_list(off):
            if t.lower() not in have:
                self.items.append([t, False, None])
        self.sort()
        self.extra = ttk.Frame(self)  # room for a button such as "Fill in from my job titles"
        self.extra.grid(row=5, column=0, sticky="w")
        if can_add:
            row = ttk.Frame(self)
            row.grid(row=4, column=0, sticky="ew", pady=(4, 0))
            row.columnconfigure(0, weight=1)
            self.new = tk.StringVar()
            entry = ttk.Entry(row, textvariable=self.new)
            entry.grid(row=0, column=0, sticky="ew")
            entry.bind("<Return>", lambda e: self.add_text(self.new.get()))
            entry.bind("<KP_Enter>", lambda e: self.add_text(self.new.get()))
            ttk.Button(row, text="Add", command=lambda: self.add_text(self.new.get())).grid(row=0, column=1, padx=(6, 0))
        self.render()

    def chip(self, item):
        text, on, _ = item
        font = self.app.font
        w = tk.Label(self.flow, text=f"{text}   \u00d7" if on else f"{text}   +", font=font, cursor="hand2", padx=10, pady=3,
                     background=SEL_BG if on else CARD_BG, foreground=TEXT if on else GREY,
                     highlightthickness=1, highlightbackground=CHIP_LINE if on else "#CFCFCF", borderwidth=0)
        w.bind("<Button-1>", lambda e, it=item: self.flip(it))
        return w

    def render(self):
        for it in self.items:
            if it[2] is not None:
                it[2].destroy()
                it[2] = None
        shown = self.items if (self.expanded or not self.limit) else self.items[:self.limit]
        for it in shown:
            it[2] = self.chip(it)
        self.flow.set_items([it[2] for it in shown])
        hidden = len(self.items) - len(shown)
        if self.limit and len(self.items) > self.limit:
            self.more.configure(text=f"Show all {len(self.items)}" if hidden else "Show fewer")
            self.more.grid()
        else:
            self.more.grid_remove()
        if getattr(self, "none_label", None) is not None:
            self.none_label.destroy()
            self.none_label = None
        if not self.items:
            self.none_label = tk.Label(self.flow, text="None yet.", font=self.app.font, foreground=GREY,
                                       background=self.app.page_bg)
            self.flow.set_items([self.none_label])

    def sort(self):
        """Chips are shown, and saved, in alphabetical order (capitals don't matter)."""
        self.items.sort(key=lambda it: (_sort_key(it[0]), it[0]))

    def set_all(self, on):
        """Select all (every chip on) or Deselect all (every chip off, still listed so it can come back)."""
        for it in self.items:
            it[1] = on
        self.render()

    def _toggle_all(self):
        self.expanded = not self.expanded
        self.render()

    def flip(self, item):
        item[1] = not item[1]
        self.render()

    def add_text(self, text):
        import presetlib
        merged, added, _skipped = presetlib.add_items([t for t, _, _ in self.items], text)
        for t in merged[len(self.items):]:
            self.items.append([t, True, None])
        self.sort()
        if added and self.limit and len(self.items) > self.limit:
            self.expanded = True
        if hasattr(self, "new"):
            self.new.set("")
        self.render()
        return added

    def add_button(self, text, command):
        ttk.Button(self.extra, text=text, command=command).pack(side="left", pady=(6, 0))

    def values(self):
        """The chips that are on: the ones used."""
        return clean_list(t for t, on, _ in self.items if on)

    def off_values(self):
        return clean_list(t for t, on, _ in self.items if not on)

    def all_values(self):
        return clean_list(t for t, _, _ in self.items)


class PointsList(ttk.Frame):
    """Rows of country + points, for country_bonus. Each row has a Remove button."""

    def __init__(self, parent, mapping, countries):
        super().__init__(parent)
        self.countries = countries
        self.columnconfigure(0, weight=1)
        self.box = ttk.Frame(self)
        self.box.grid(row=0, column=0, sticky="ew")
        ttk.Button(self, text="Add a country", command=lambda: self.add_row(focus=True)).grid(row=1, column=0, sticky="w", pady=(4, 0))
        self.rows = []
        for c, pts in (mapping or {}).items():
            self.add_row(c, pts)

    def add_row(self, country="", points=5, focus=False):
        fr = ttk.Frame(self.box)
        row = {"frame": fr, "country": tk.StringVar(value=country), "points": tk.StringVar(value=str(points))}
        combo = ttk.Combobox(fr, textvariable=row["country"], values=self.countries, state="readonly", width=22)
        combo.pack(side="left", pady=1)
        ttk.Label(fr, text="+").pack(side="left", padx=(6, 2))
        ttk.Spinbox(fr, from_=0, to=50, textvariable=row["points"], width=5).pack(side="left", padx=(0, 10))
        ttk.Button(fr, text="Remove", style="Small.TButton", command=lambda: self.remove(row)).pack(side="left")
        fr.pack(anchor="w")
        self.rows.append(row)
        if focus:
            combo.focus_set()

    def remove(self, row):
        row["frame"].destroy()
        self.rows.remove(row)

    def values(self):
        out = {}
        for row in self.rows:
            c = row["country"].get().strip()
            try:
                pts = int(float(row["points"].get() or 0))
            except ValueError:
                pts = 0
            if c and pts > 0:
                out[c] = pts
        return out


class CountryPicker(ttk.Frame):
    """Regions on the left, the chosen region's countries on the right, a summary underneath."""

    def __init__(self, parent, groups, selected, locked=None, height=240, empty_text="No countries included yet."):
        super().__init__(parent)
        self.groups, self.empty_text = groups, empty_text
        self.locked = locked or {}  # country -> why it cannot be chosen here
        self.vars = {c: tk.BooleanVar(value=c in selected and c not in self.locked) for cs in groups.values() for c in cs}
        app = parent.winfo_toplevel().app

        top = ttk.Frame(self)
        top.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        ttk.Button(top, text="Include every country", command=lambda: self._set_all(True)).pack(side="left")
        ttk.Button(top, text="Clear all", command=lambda: self._set_all(False)).pack(side="left", padx=6)

        left = ttk.Frame(self)
        left.grid(row=1, column=0, sticky="nsw", padx=(0, 12))
        ttk.Label(left, text="Regions", style="Bold.TLabel").pack(anchor="w")
        self.regions = list(groups)
        self.listbox = tk.Listbox(left, exportselection=False, activestyle="none", height=min(len(self.regions), 10),
                                  width=26, font=app.font, selectbackground=SEL_BG, selectforeground=TEXT)
        self.listbox.pack(anchor="nw", fill="y", expand=True)
        self.listbox.bind("<<ListboxSelect>>", lambda e: self._show(self._region()))

        right = ttk.Frame(self)
        right.grid(row=1, column=1, sticky="nsew")
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)
        head = ttk.Frame(right)
        head.pack(fill="x")
        self.region_label = ttk.Label(head, style="Bold.TLabel")
        self.region_label.pack(side="left")
        ttk.Button(head, text="Include this region", command=lambda: self._set_region(True)).pack(side="left", padx=(16, 6))
        ttk.Button(head, text="Clear this region", command=lambda: self._set_region(False)).pack(side="left")
        self.box = ScrollFrame(right, height=height)
        self.box.pack(fill="both", expand=True, pady=(4, 0))
        self.summary = autowrap(ttk.Label(self, style="Note.TLabel", justify="left"))
        self.summary.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        first = next((i for i, r in enumerate(self.regions) if any(self.vars[c].get() for c in groups[r])), 0)
        self._refresh()
        self.listbox.selection_set(first)
        self._show(self.regions[first])

    def _region(self):
        sel = self.listbox.curselection()
        return self.regions[sel[0]] if sel else self.regions[0]

    def _show(self, region):
        for w in self.box.inner.winfo_children():
            w.destroy()
        self.region_label.configure(text=f"Countries in {region}")
        cols = 3
        countries = self.groups[region]
        rows = max(1, -(-len(countries) // cols))  # alphabetical down each column, then on to the next column
        for i, c in enumerate(countries):
            note = self.locked.get(c)
            cb = ttk.Checkbutton(self.box.inner, text=c + (f"  ({note})" if note else ""), variable=self.vars[c],
                                 command=self._refresh)
            if note:
                cb.state(["disabled"])
            cb.grid(row=i % rows, column=i // rows, sticky="w", padx=(4, 16), pady=1)
        self.box.canvas.yview_moveto(0)

    def _set_all(self, value):
        for c, v in self.vars.items():
            v.set(value and c not in self.locked)
        self._refresh()

    def _set_region(self, value):
        for c in self.groups[self._region()]:
            self.vars[c].set(value and c not in self.locked)
        self._refresh()

    def _refresh(self):
        sel = self.listbox.curselection()
        self.listbox.delete(0, "end")
        for r in self.regions:
            n = sum(self.vars[c].get() for c in self.groups[r])
            self.listbox.insert("end", f"{r}  ({n} of {len(self.groups[r])})")
        if sel:
            self.listbox.selection_set(sel[0])
        chosen = self.values()
        if not chosen:
            self.summary.configure(text=self.empty_text)
        else:
            shown = ", ".join(chosen[:12]) + (f" and {len(chosen) - 12} more" if len(chosen) > 12 else "")
            self.summary.configure(text=f"{len(chosen)} countr{'y' if len(chosen) == 1 else 'ies'} included: {shown}")
        if hasattr(self, "on_change"):
            self.on_change()

    def values(self):
        return sorted((c for c, v in self.vars.items() if v.get() and c not in self.locked), key=_sort_key)


class CommandWindow(tk.Toplevel):
    """Runs one DArcane Careers command (such as rescore) and shows what it prints."""

    def __init__(self, app, title, args, done=None):
        super().__init__(app.root)
        self.title(title)
        self.transient(app.root)
        self.geometry(f"{app.px(680)}x{app.px(380)}")
        self.done, self.lines, self.code = done, queue.Queue(), None
        ttk.Label(self, text=title, style="Head.TLabel").pack(anchor="w", padx=12, pady=(10, 4))
        self.status = ttk.Label(self, text="Working... this window updates as it goes.", style="Note.TLabel")
        self.status.pack(anchor="w", padx=12)
        self.text = tk.Text(self, height=12, wrap="word", font=app.font)
        self.text.pack(fill="both", expand=True, padx=12, pady=8)
        self.close_btn = ttk.Button(self, text="Close", command=self._close, state="disabled")
        self.close_btn.pack(anchor="e", padx=12, pady=(0, 10))
        self.protocol("WM_DELETE_WINDOW", self._close)
        threading.Thread(target=self._run, args=(paths.self_command(*args),), daemon=True).start()
        self.after(150, self._poll)

    def _run(self, cmd):
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
        try:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 env=env, **paths.no_window())
            for raw in iter(p.stdout.readline, b""):
                self.lines.put(raw.decode("utf-8", "replace").rstrip())
            self.code = p.wait()
        except OSError as e:
            self.lines.put(f"Could not start it: {e}")
            self.code = -1

    def _poll(self):
        while not self.lines.empty():
            self.text.insert("end", self.lines.get() + "\n")
            self.text.see("end")
        if self.code is None:
            self.after(150, self._poll)
            return
        self.status.configure(text="Finished." if self.code == 0 else f"Stopped with an error (code {self.code}). "
                              "The messages above say why.")
        self.close_btn.configure(state="normal")

    def _close(self):
        if self.code is None:
            if not messagebox.askyesno("Still working", "This is still running. Close the window anyway? "
                                       "It keeps running in the background.", parent=self):
                return
        self.destroy()
        if self.done:
            self.done(self.code)


# --------------------------------------------------------------------------- the window
class SetupApp:
    """The DArcane Careers window. start: 'auto' (Setup on a first launch, otherwise Home), 'setup' or 'home'."""

    def __init__(self, profile_path, root=None, start="setup"):
        self.cat = catalog()
        self.presets = sw.presets()
        self.return_to = None  # while adding a job profile: the one to go back to
        self._load(profile_path)
        self.groups = country_groups()
        self.all_countries = sorted({c for cs in self.groups.values() for c in cs}, key=_sort_key)
        self.check_proc = None
        self.after_id = None

        if sys.platform.startswith("win"):
            try:  # sharp text on high-resolution screens
                import ctypes
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except (AttributeError, OSError):
                pass
        self.root = root or tk.Tk()
        self.root.app = self
        self.scale = max(1.0, float(self.root.tk.call("tk", "scaling")) / 1.3333)
        self.root.title("DArcane Careers")
        self._set_icon()
        self.root.report_callback_exception = self._error
        self._styles()
        w, h = self.px(1080), self.px(740)
        sw_, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w, h = min(w, sw_ - 40), min(h, sh - 80)
        self.root.geometry(f"{w}x{h}+{max(0, (sw_ - w) // 2)}+{max(0, (sh - h) // 3)}")
        self.root.minsize(min(self.px(900), w), min(self.px(620), h))
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind_all("<MouseWheel>", self._wheel)
        self.root.bind_all("<Button-4>", self._wheel)
        self.root.bind_all("<Button-5>", self._wheel)

        self.steps = [
            ("Role", "Role", self.step_role),
            ("Job Match", "Job Match", self.step_match),
            ("Location", "Location", self.step_where),
            ("Scheduling", "Scheduling", self.step_start),
        ]
        self.current = None
        self.collectors = []
        self.screen = None
        if start == "home" or (start == "auto" and not self.first_run):
            self.show_home()
        else:
            self.show_setup(0)

    def _load(self, profile_path, new_name=None):
        """Work on this job profile. new_name: a new, not yet saved job profile with that name."""
        self.profile_path = Path(profile_path)
        self.data_dir = self.profile_path.parent
        self.first_run = not self.profile_path.exists()
        self.adding = new_name is not None
        if self.first_run:
            self.applied_preset = self._first_role()
            self.prof = sw.new_profile(self.applied_preset)
            sw.put(self.prof, (ROLE_KEY,), self.applied_preset.stem)
            if new_name is not None:
                profiles.prepare(self.prof, new_name, self.profile_path)
            self.before = sw.new_profile()
        else:
            self.prof = sw.load(self.profile_path)
            self.before = sw.load(self.profile_path)
            self.applied_preset = saved_role(self.prof, self.cat)
        self.check_proc = None

    def profile_name(self):
        return profiles.name_of(self.profile_path, self.prof)

    def switch_profile(self, profile_path):
        self._load(profile_path)
        self.show_home()

    def add_profile(self):
        """Ask for a name, then go through the four steps for a new job profile."""
        from tkinter import simpledialog
        root = profiles.data_root(self.profile_path)
        prompt = ("Name the new job profile, for example Data analyst.\n\nIt gets its own settings and its own job list. "
                  "All job profiles share the Company List.")
        while True:
            name = simpledialog.askstring("Add a job profile", prompt, parent=self.root)
            if name is None:
                return
            problem = profiles.check_name(name, root)
            if not problem:
                break
            messagebox.showwarning("Please choose another name", problem, parent=self.root)
        self.return_to = self.profile_path
        self._load(profiles.new_profile_path(name, root), new_name=name.strip())
        self.screen = None
        self.show_setup(0)

    def _cancel_adding(self):
        """Leave a new job profile that was never saved: remove its empty folder and go back."""
        folder = self.profile_path.parent
        try:
            if profiles.is_extra(self.profile_path) and not any(folder.iterdir()):
                folder.rmdir()
        except OSError:
            pass
        back, self.return_to = self.return_to, None
        self._load(back or paths.default_profile())

    def _first_role(self):
        """On a first launch the first role in the list is chosen (the first family, its first role)."""
        if self.cat["families"]:
            return Path(self.cat["families"][0]["roles"][0]["file"])
        return Path(self.cat["custom"]["file"])

    # ---- look and feel ---------------------------------------------------
    def px(self, n):
        return int(n * getattr(self, "scale", 1.0))

    def _image(self, name):
        """A picture from the assets folder, at double size on high-resolution screens. None if it can't be shown."""
        assets = paths.RESOURCE_DIR / "assets"
        file = assets / f"{name}@2x.png" if self.px(10) >= 18 else assets / f"{name}.png"  # 2x from 180% scaling up
        try:
            return tk.PhotoImage(file=str(file))
        except tk.TclError:
            return None

    def _set_icon(self):
        """The badge in the title bar and taskbar, for this window and every window it opens."""
        assets = paths.RESOURCE_DIR / "assets"
        try:
            if sys.platform == "win32":
                self.root.iconbitmap(default=str(assets / "darcane.ico"))
            else:
                self._icon = tk.PhotoImage(file=str(assets / "darcane.png"))
                self.root.iconphoto(True, self._icon)
        except tk.TclError:
            pass  # no icon file, or Tk can't show it: keep the default icon

    @staticmethod
    def _version():
        try:
            import jobhunt
            return jobhunt.__version__
        except Exception:
            return ""

    def _styles(self):
        st = ttk.Style(self.root)
        for theme in ("vista", "aqua", "clam"):
            if theme in st.theme_names():
                st.theme_use(theme)
                break
        if st.theme_use() == "clam":
            # clam draws a ticked box as an X, which reads as "delete". Borrow the tick mark from the alt theme.
            try:
                st.element_create("Tick.indicator", "from", "alt", "Checkbutton.indicator")

                def swap(layout):
                    return [("Tick.indicator" if name == "Checkbutton.indicator" else name,
                             {**opts, **({"children": swap(opts["children"])} if "children" in opts else {})})
                            for name, opts in layout]
                st.layout("TCheckbutton", swap(st.layout("TCheckbutton")))
            except tk.TclError:
                pass
        base = tkfont.nametofont("TkDefaultFont")
        base.configure(size=max(10, base.cget("size")))
        tkfont.nametofont("TkTextFont").configure(size=base.cget("size"))
        self.font = base
        fam, size = base.cget("family"), base.cget("size")
        self.bold = tkfont.Font(family=fam, size=size, weight="bold")
        self.head = tkfont.Font(family=fam, size=size + 7, weight="bold")
        self.big = tkfont.Font(family=fam, size=size + 12, weight="bold")
        self.underline = tkfont.Font(family=fam, size=size, underline=1)
        self.page_bg = st.lookup("TFrame", "background") or "#F0F0F0"
        st.configure("Head.TLabel", foreground=TEXT, font=self.head)
        st.configure("Note.TLabel", foreground=GREY)
        st.configure("Bold.TLabel", font=self.bold, foreground=TEXT)
        st.configure("Link.TLabel", foreground=BLUE, font=self.underline)
        st.configure("Problem.TLabel", foreground=RED, font=self.bold)
        st.configure("Primary.TButton", font=self.bold, padding=(14, 6))
        st.configure("Plain.TButton", padding=(14, 6))
        st.configure("Small.TButton", padding=(6, 0))

    # ---- the frame every screen shares -------------------------------------
    def _clear(self):
        if self.after_id:
            try:
                self.root.after_cancel(self.after_id)
            except tk.TclError:
                pass
            self.after_id = None
        for w in self.root.winfo_children():
            if not isinstance(w, tk.Toplevel):
                w.destroy()
        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(0, weight=1)

    def _side(self):
        side = tk.Frame(self.root, background=SIDE_BG, borderwidth=0, width=self.px(240))
        side.grid(row=0, column=0, rowspan=2, sticky="ns")
        self.logo = self._image("wordmark")
        if self.logo:  # the company logo, always the biggest mark in the window
            tk.Label(side, image=self.logo, background=SIDE_BG, borderwidth=0, padx=0).pack(anchor="w", padx=(16, 14), pady=(16, 6))
            tk.Label(side, text="Careers", font=self.bold, background=SIDE_BG, fg=PURPLE).pack(anchor="w", padx=14, pady=(0, 12))
        else:
            tk.Label(side, text="DArcane Careers", font=self.bold, background=SIDE_BG, fg=PURPLE).pack(anchor="w", padx=14, pady=(14, 12))
        return side

    def _side_link(self, side, text, command, on=False):
        lab = tk.Label(side, text=text, anchor="w", font=self.bold if on else self.font, background=SEL_BG if on else SIDE_BG,
                       fg=TEXT, padx=10, pady=6, cursor="hand2", width=26)
        lab.pack(fill="x", padx=6, pady=1)
        lab.bind("<Button-1>", lambda e: command())
        return lab

    def _main(self):
        main = ttk.Frame(self.root, padding=(self.px(24), self.px(18), self.px(24), 0))
        main.grid(row=0, column=1, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(2, weight=1)
        return main

    def _heading(self, main, title, sentence):
        ttk.Label(main, text=title, style="Head.TLabel").grid(row=0, column=0, sticky="w")
        autowrap(ttk.Label(main, text=sentence, style="Note.TLabel", justify="left")).grid(
            row=1, column=0, sticky="ew", pady=(4, 12))

    def _bottom(self):
        bar = ttk.Frame(self.root, padding=(self.px(24), self.px(10)))
        bar.grid(row=1, column=1, sticky="ew")
        return bar

    def note(self, parent, text, **kw):
        return autowrap(ttk.Label(parent, text=text, style="Note.TLabel", justify="left", **kw))

    def box(self, parent, title, lines, bg=NOTE_BG, fg=TEXT):
        b = tk.Frame(parent, background=bg, highlightthickness=0)
        if title:
            tk.Label(b, text=title, font=self.bold, background=bg, fg=fg, anchor="w").pack(anchor="w", padx=12, pady=(10, 2))
        for line in lines:
            autowrap(tk.Label(b, text=line, font=self.font, background=bg, fg=fg, justify="left", anchor="w"),
                     margin=8).pack(anchor="w", fill="x", padx=12)
        tk.Frame(b, height=8, background=bg).pack()
        return b

    def value(self, key, default=None):
        return sw.get(self.prof, tuple(key.split(".")), default)

    def items(self, key):
        return [str(x) for x in (self.value(key) or [])]

    def set_list(self, key, values):
        f = FIELD.get(key)
        sw.put(self.prof, tuple(key.split(".")), sw.as_seq(list(values), f.style if f else "flow"))

    def chips(self, parent, key, label, hint, limit=None, can_add=True, exclude=()):
        """A ChipList for one profile list; what is off is kept in the profile's unticked section."""
        drop = {x.lower() for x in exclude}
        lst = ChipList(self, parent, label, hint, [x for x in self.items(key) if x.lower() not in drop],
                       [str(x) for x in sw.unticked(self.prof, key) if str(x).lower() not in drop], limit=limit, can_add=can_add)

        def keep():
            self.set_list(key, lst.values())
            sw.set_unticked(self.prof, key, sw.as_seq(lst.off_values(), "flow") if lst.off_values() else None)
        self.collectors.append(keep)
        return lst

    # ---- Setup: moving between steps ---------------------------------------------
    def show_setup(self, n=0):
        if self.screen != "setup":
            self._clear()
            self.screen, self.current = "setup", None
            side = self._side()
            self.nav = [self._side_link(side, f"{i + 1}. {title}", lambda i=i: self.go(i)) for i, (title, _, _) in enumerate(self.steps)]
            if not self.first_run or self.adding:
                tk.Frame(side, height=self.px(18), background=SIDE_BG).pack()
                self._side_link(side, "Back to Home", self.leave_setup)
            self.page = self._main()
            self.bottom = self._bottom()
        self.go(n)

    def go(self, n):
        if n == self.current:
            return
        if self.current is not None and not self.collect():
            return
        self.current = n
        for w in list(self.page.winfo_children()) + list(self.bottom.winfo_children()):
            w.destroy()
        self.collectors = []
        _, title, build = self.steps[n]
        for i, lab in enumerate(self.nav):
            on = i == n
            lab.configure(background=SEL_BG if on else SIDE_BG, font=self.bold if on else self.font)
        self.body = ttk.Frame(self.page)
        self.body.grid(row=2, column=0, sticky="nsew")
        self.body.columnconfigure(0, weight=1)
        build(title)
        if n < 3:
            if n > 0:
                ttk.Button(self.bottom, text="Back", style="Plain.TButton", command=self.back).pack(side="left")
            self.continue_btn = ttk.Button(self.bottom, text="Continue", style="Primary.TButton", command=self.next)
            self.continue_btn.pack(side="right")

    def scroll_body(self):
        """The step's content in a scrolling area, for the longer steps."""
        self.body.rowconfigure(0, weight=1)
        sf = ScrollFrame(self.body, height=self.px(300))
        sf.grid(row=0, column=0, sticky="nsew")
        sf.inner.columnconfigure(0, weight=1)
        return sf

    def next(self):
        self.go(self.current + 1)

    def back(self):
        if self.current > 0:
            self.go(self.current - 1)

    def collect(self):
        """Copy what is on screen into the settings (in memory). False = stay on this step."""
        for fn in self.collectors:
            if fn() is False:
                return False
        return True

    def leave_setup(self):
        """Back to Home from Setup, asking first if something changed."""
        if self.adding and self.first_run:
            if messagebox.askyesno("Stop adding this job profile?", f"The job profile {self.profile_name()} is not saved "
                                   "yet. Go back to Home without it?", parent=self.root):
                self._cancel_adding()
                self.show_home()
            return
        try:
            self.collect()
        except Exception:
            traceback.print_exc()
        if self.unsaved():
            ans = messagebox.askyesnocancel("Keep your changes?", "You changed what DArcane Careers looks for. "
                                            "Save the changes?", parent=self.root)
            if ans is None:
                return
            if ans:
                if not self.save():
                    return
            else:
                self.prof = sw.load(self.profile_path)
                self.applied_preset = saved_role(self.prof, self.cat)
        self.show_home()

    # ---- Step 1. Role ------------------------------------------------------------
    def step_role(self, title):
        self._heading(self.page, title, "Choose a family, then a role. Titles and search words fill in from that role. "
                      "You can change them next.")
        self.role_choice = tk.StringVar(value="keep" if not self.first_run else str(self.applied_preset or ""))
        b = self.body
        r = 0
        if not self.first_run:
            ttk.Radiobutton(b, text="Keep my current settings", value="keep", variable=self.role_choice,
                            command=self._show_role).grid(row=r, column=0, sticky="w", pady=(0, 8))
            r += 1
        panes = ttk.Frame(b)
        panes.grid(row=r, column=0, sticky="nsew")
        b.rowconfigure(r, weight=1)
        panes.columnconfigure(0, weight=1, uniform="panes")
        panes.columnconfigure(1, weight=1, uniform="panes")
        panes.rowconfigure(1, weight=1)
        ttk.Label(panes, text="Family", style="Bold.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(panes, text="Role", style="Bold.TLabel").grid(row=0, column=1, sticky="w", padx=(16, 0))
        lb = {"exportselection": False, "activestyle": "none", "font": self.font, "selectbackground": SEL_BG,
              "selectforeground": TEXT, "highlightthickness": 1, "borderwidth": 0, "height": 12}
        self.family_list = tk.Listbox(panes, **lb)
        self.family_list.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        self.role_list = tk.Listbox(panes, **lb)
        self.role_list.grid(row=1, column=1, sticky="nsew", padx=(16, 0), pady=(4, 0))
        self.families = [(f["name"], [(r["name"], Path(r["file"])) for r in f["roles"]]) for f in self.cat["families"]]
        if self.cat["custom"]:
            self.families.append((self.cat["custom"]["name"], [(self.cat["custom"]["name"], Path(self.cat["custom"]["file"]))]))
        for name, _ in self.families:
            self.family_list.insert("end", name)
        self.family_list.bind("<<ListboxSelect>>", lambda e: self._pick_family())
        self.role_list.bind("<<ListboxSelect>>", lambda e: self._pick_role())
        self.role_info = ttk.Frame(b)
        self.role_info.grid(row=r + 1, column=0, sticky="ew", pady=(12, 0))
        self.role_info.columnconfigure(0, weight=1)
        start = self.applied_preset
        fi = next((i for i, (_, roles) in enumerate(self.families) if any(p == start for _, p in roles)), 0 if self.first_run else None)
        if fi is not None:
            self.family_list.selection_set(fi)
            self.family_list.see(fi)
            self._fill_roles(fi, select=start)
        self._show_role()
        self.collectors.append(self._leave_role)

    def _fill_roles(self, fi, select=None):
        self.role_list.delete(0, "end")
        for name, _ in self.families[fi][1]:
            self.role_list.insert("end", name)
        ri = next((i for i, (_, p) in enumerate(self.families[fi][1]) if p == select), None)
        if ri is not None:
            self.role_list.selection_set(ri)
            self.role_list.see(ri)

    def _pick_family(self):
        sel = self.family_list.curselection()
        if not sel:
            return
        self._fill_roles(sel[0], select=Path(self.role_choice.get()) if self.role_choice.get() not in ("", "keep") else None)
        if len(self.families[sel[0]][1]) == 1:  # Custom has one entry: choose it straight away
            self.role_list.selection_set(0)
            self._pick_role()

    def _pick_role(self):
        fs, rs = self.family_list.curselection(), self.role_list.curselection()
        if not fs or not rs:
            return
        self.role_choice.set(str(self.families[fs[0]][1][rs[0]][1]))
        self._show_role()

    def _show_role(self):
        for w in self.role_info.winfo_children():
            w.destroy()
        choice = self.role_choice.get()
        path = self.applied_preset if choice == "keep" else (Path(choice) if choice else None)
        if not path:
            if choice == "keep":
                self.box(self.role_info, "Your current settings", ["Your saved titles, skills and search words are kept."]).grid(
                    row=0, column=0, sticky="ew")
            return
        import presetlib
        d = presetlib.read_preset(path)
        name = d.get("role") or d.get("family") or path.stem
        lines = [str(d.get("description") or "")]
        examples = d.get("examples") or []
        n = len((d.get("values") or {}).get("target_titles") or [])
        if examples:
            lines.append("For example: " + ", ".join(examples[:3]) + (f". {n} titles in all." if n else "."))
        if choice == "keep":
            name = f"Your current settings ({name})"
        self.box(self.role_info, name, [x for x in lines if x]).grid(row=0, column=0, sticky="ew")

    def _leave_role(self):
        choice = self.role_choice.get()
        if choice in ("", "keep"):
            return True
        path = Path(choice)
        if path == self.applied_preset and self.first_run:
            return True
        changed = self._role_edited() if self.first_run else True
        if changed and not messagebox.askyesno("Change role?", "This replaces your titles, skills, and search words. "
                                               "Countries and pay stay.", parent=self.root):
            return False
        sw.apply_preset(self.prof, path)
        sw.put(self.prof, (ROLE_KEY,), path.stem)
        self.applied_preset = path
        if not self.first_run:
            self.role_choice.set("keep")
        return True

    def _role_edited(self):
        """True if anything a role replaces (titles, levels, skills, hide words) was changed since the role filled it in.
        The job profile's name, its file names, countries and pay don't count: a new role keeps them."""
        import presetlib
        base = sw.new_profile(self.applied_preset)
        for key in presetlib.REPLACED_KEYS:
            if key == "workday_search_terms":  # made from the job titles, so it follows them
                continue
            if _plain(sw.get(base, (key,))) != _plain(sw.get(self.prof, (key,))):
                return True
            if _plain(sw.unticked(base, key)) != _plain(sw.unticked(self.prof, key)):
                return True
        return False

    # ---- Step 3. Location ------------------------------------------------
    def step_where(self, title):
        self._heading(self.page, title, "Jobs in the countries you include get a full location match.")
        inner = self.scroll_body().inner
        good, bad = known_countries(self.value("countries_favored"))
        self.where_problem = ttk.Label(inner, style="Problem.TLabel")
        self.fav_picker = CountryPicker(inner, self.groups, set(good), height=self.px(190), empty_text=NO_COUNTRIES)
        self.fav_picker.grid(row=0, column=0, sticky="ew")
        self.fav_picker.on_change = lambda: self.where_problem.grid_remove()
        self.note(inner, "Countries not selected will still be included in the results with a lower ranking score.").grid(
            row=1, column=0, sticky="ew", pady=(2, 0))
        if bad:
            self.note(inner, "Not recognised as countries, so they will be removed when you save: " + ", ".join(bad)).grid(
                row=2, column=0, sticky="ew", pady=(4, 0))
        opts = ttk.Frame(inner)
        opts.grid(row=3, column=0, sticky="ew", pady=(14, 6))
        self.remote_var = tk.BooleanVar(value=bool(self.value("accept_remote", True)))
        self.open_var = tk.BooleanVar(value=any(w.lower() in OPEN_WORDS for w in self.items("locations_ok")))
        for var, text, hint in [
                (self.remote_var, "Include remote jobs that require one of these countries.",
                 "The posting says remote and names a country you included."),
                (self.open_var, "Include jobs with no country limit.",
                 "The posting says worldwide, anywhere, or does not name a country.")]:
            ttk.Checkbutton(opts, text=text, variable=var, command=lambda: self.where_problem.grid_remove()).pack(anchor="w", pady=(4, 0))
            ttk.Label(opts, text=hint, style="Note.TLabel").pack(anchor="w", padx=(24, 0))
        self.where_problem.grid(row=4, column=0, sticky="w")
        self.where_problem.grid_remove()

        fold = Fold(inner, "Show more location options")
        fold.grid(row=5, column=0, sticky="ew", pady=(8, 12))
        more = fold.body
        ttk.Label(more, text="Countries to leave out", style="Bold.TLabel").grid(row=0, column=0, sticky="w")
        self.note(more, "Countries selected here will be explicitly excluded from the results.").grid(row=1, column=0, sticky="ew")
        exc, _ = known_countries(self.value("countries_excluded"))
        self.exc_picker = CountryPicker(more, self.groups, set(exc), locked={c: "included" for c in good},
                                        height=self.px(160), empty_text="No countries left out.")
        self.exc_picker.grid(row=2, column=0, sticky="ew", pady=(4, 0))
        self.note(more, "Hong Kong SAR and Macao SAR are listed on their own in East Asia, next to China. Leaving out "
                  "China does not leave them out: choose them too if you don't want jobs there.").grid(
            row=3, column=0, sticky="ew", pady=(4, 12))
        self.chips(more, "restricted_regions", "Places you cannot live or work",
                   "A remote job open only to people in one of these places is ranked lower, unless it is a country you included.").grid(
            row=4, column=0, sticky="ew", pady=(0, 12))
        bonus = {}
        for k, v in (self.value("country_bonus") or {}).items():
            c = sw.canonical_country(str(k))
            if c:
                bonus[c] = v
        ttk.Label(more, text="Rank some countries higher", style="Bold.TLabel").grid(row=5, column=0, sticky="w")
        self.note(more, "Jobs in these countries rank higher, for example Portugal +8.").grid(row=6, column=0, sticky="ew")
        self.points = PointsList(more, bonus, self.all_countries)
        self.points.grid(row=7, column=0, sticky="ew", pady=(4, 12))
        self.chips(more, "locations_ok", "Other place words",
                   "A job whose location has one of these words, such as a city, gets a full location match.",
                   exclude=OPEN_WORDS).grid(row=8, column=0, sticky="ew", pady=(0, 12))
        self.chips(more, "unrestricted_hints", "Words that mean no country limit",
                   "A remote job whose location has one of these is never treated as limited to one place.").grid(
            row=9, column=0, sticky="ew", pady=(0, 12))
        self.collectors.insert(0, self._leave_where)
        self.collectors.append(self._keep_open_words)  # after the place-word chips are kept

    def _leave_where(self):
        fav = self.fav_picker.values()
        if not fav and not self.open_var.get():
            self.where_problem.configure(text=NO_COUNTRIES)
            self.where_problem.grid()
            return False
        self.set_list("countries_favored", fav)
        self.set_list("countries_excluded", [c for c in self.exc_picker.values() if c not in fav])
        sw.put(self.prof, ("accept_remote",), bool(self.remote_var.get()))
        sw.put(self.prof, ("country_bonus",), sw.CommentedMap(self.points.values()))
        return True

    def _keep_open_words(self):
        """After the chips are saved: put worldwide and anywhere back into the place words, or take them out."""
        words = [w for w in self.items("locations_ok") if w.lower() not in OPEN_WORDS]
        if self.open_var.get():
            words += list(OPEN_WORDS)
        self.set_list("locations_ok", words)

    # ---- Step 2. Job Match ---------------------------------------------------
    def step_match(self, title):
        self._heading(self.page, title, "These came from the role you picked. Click \u00d7 to turn one off: it turns grey and "
                      "isn't used. Click it again to turn it back on. Type or paste additional items in the text box "
                      "below each list, then click Add.")
        inner = self.scroll_body().inner
        r = 0

        def place(w, gap=14):
            nonlocal r
            w.grid(row=r, column=0, sticky="ew", pady=(0, gap))
            r += 1
        self._titles_chips = self.chips(inner, "target_titles", "Job titles to look for",
                                        "A job whose title contains one of these is a full title match. Big employers' "
                                        "job sites (Workday and Oracle) are searched with each title, so each title over "
                                        "5 adds to the check time.", limit=10)
        place(self._titles_chips)
        place(self.chips(inner, "keywords_must", "Key skills",
                         "A job whose description mentions these ranks higher. Key skills count twice as much as nice-to-have skills."))
        place(self.chips(inner, "keywords_nice", "Nice-to-have skills",
                         "These also raise a job's rank, a little less than key skills."))
        place(self.chips(inner, "avoid_title_terms", "Hide a job that says",
                         "A job whose title has one of these words is left out of the job list."))
        self.collectors.append(lambda: self.set_list("workday_search_terms", self._titles_chips.values()))
        pay = ttk.Frame(inner)
        ttk.Label(pay, text="Minimum yearly pay in USD", style="Bold.TLabel").pack(anchor="w")
        self.salary = tk.StringVar(value=str(self.value("min_salary_usd", 0) or 0))
        ttk.Entry(pay, textvariable=self.salary, width=14).pack(anchor="w", pady=(4, 2))
        autowrap(ttk.Label(pay, text="0 means ignore pay. A posting that shows a US salary below this ranks lower: 10 is "
                           "taken off its score of 100. It is not removed from the job list.", style="Note.TLabel",
                           justify="left")).pack(anchor="w", fill="x")
        place(pay)
        self.collectors.append(lambda: self._put_int("min_salary_usd", self.salary, 0, 10_000_000, "Minimum yearly pay"))

        fold = Fold(inner, "Adjust level and skill weighting")
        place(fold)
        adv = fold.body
        sat = self.value("keyword_saturation", 8) or 8
        a = 0

        def put(w, gap=12):
            nonlocal a
            w.grid(row=a, column=0, sticky="ew", pady=(0, gap))
            a += 1
        put(self.box(adv, "How a job is ranked", [
            "A title with a level word you want gets full level points. Stretch: 70%. Acceptable: 60%. None of these: 40%.",
            f"Each key skill found in a job earns 2 points, each nice-to-have skill 1 point (both are set under Job Match). "
            f"{sat} points earn the full skills score.",
            "Each phrase in 'Lower a job whose description says' takes 10 points off the job's score."]))
        for key, label, hint in [
                ("title_keywords", "Job Title Words", "Get partial ranking score when a job title contains both a title "
                 "word listed below AND a selection from \"Job levels you want\"."),
                ("seniority_preferred", "Job levels you want (Responsibility level)", ""),
                ("seniority_acceptable", "Job Levels that are Acceptable", ""),
                ("seniority_stretch", "Stretch Job Levels", ""),
                ("avoid_description_terms", "Lower a job whose description says (-10 each)",
                 "For example: relocation required. The job stays in the list with a lower score."),
                ("lower_priority_title_terms", "Titles to rank lower",
                 "Matching titles stay in the job list but lose points and are marked Lower priority.")]:
            put(self.chips(adv, key, label, hint))
        nums = ttk.Frame(adv)
        put(nums)
        self.lower_points = tk.StringVar(value=str(self.value("lower_priority_points", 15)))
        self.remote_bonus = tk.StringVar(value=str(self.value("remote_bonus", 0) or 0))
        for i, (text, var, high) in enumerate([("Points taken off titles to rank lower", self.lower_points, 100),
                                               ("Extra points for remote jobs with no country limit", self.remote_bonus, 50)]):
            ttk.Label(nums, text=text + ":").grid(row=i, column=0, sticky="w", pady=2)
            ttk.Spinbox(nums, from_=0, to=high, textvariable=var, width=6).grid(row=i, column=1, sticky="w", padx=8)
        self.collectors.append(lambda: self._put_int("lower_priority_points", self.lower_points, 0, 100, "Points taken off"))
        self.collectors.append(lambda: self._put_int("remote_bonus", self.remote_bonus, 0, 50, "Extra points"))

    def _put_int(self, key, var, low, high, what):
        try:
            n = int(float(str(var.get() or 0).replace(",", "")))
        except ValueError:
            messagebox.showwarning("Please check a number", f"{what}: type a whole number from {low} to {high}.",
                                   parent=self.root)
            return False
        sw.put(self.prof, tuple(key.split(".")), max(low, min(high, n)))
        return True

    # ---- Step 4. Scheduling -----------------------------------------------------------
    def step_start(self, title):
        import browser
        import scheduler
        self._heading(self.page, title, "DArcane Careers reads company career pages and writes the jobs that match "
                      "to your job list.")
        b = self.body
        n = self._site_count()
        self.box(b, f"{n} company career pages are included", ["You can add a company or pause one later."]).grid(
            row=0, column=0, sticky="ew", pady=(0, 14))

        rep = ttk.Frame(b)
        rep.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        rep.columnconfigure(0, weight=1)
        state = scheduler.status(self.profile_path) if not self.first_run else None
        saved = self.value(SCHEDULE_KEY) or {}
        found = re.search(r"(\d{1,2}):(\d{2})", state or "")
        time_text = str(saved.get("time") or (f"{int(found.group(1)):02d}:{found.group(2)}" if found else "04:00"))
        days = scheduler.clean_days(saved.get("days")) if saved.get("days") else list(range(7))
        self.repeat_var = tk.BooleanVar(value=bool(state))
        self.repeat_time = tk.StringVar(value=time_text)
        self.day_vars = [tk.BooleanVar(value=d in days) for d in range(7)]
        ttk.Checkbutton(rep, text="Check automatically", variable=self.repeat_var).grid(row=0, column=0, sticky="w")
        on = ttk.Frame(rep)
        on.grid(row=1, column=0, sticky="w", padx=(24, 0), pady=(6, 0))
        ttk.Label(on, text="On:").pack(side="left", padx=(0, 6))
        for d, name in enumerate(scheduler.DAY_NAMES):
            ttk.Checkbutton(on, text=name, variable=self.day_vars[d]).pack(side="left", padx=(0, 10))
        at = ttk.Frame(rep)
        at.grid(row=2, column=0, sticky="w", padx=(24, 0), pady=(6, 0))
        ttk.Label(at, text="At:").pack(side="left")
        ttk.Entry(at, textvariable=self.repeat_time, width=7).pack(side="left", padx=6)
        ttk.Label(at, text="(24-hour time, for example 04:00)", style="Note.TLabel").pack(side="left")
        self.note(rep, "Every day, or just the days you choose, such as Mon, Wed and Fri. A check on a chosen day also "
                  "reads the companies set for the days skipped before it.").grid(row=3, column=0, sticky="ew", padx=(24, 0), pady=(6, 0))

        folder = ttk.Frame(b)
        folder.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        folder.columnconfigure(0, weight=1)
        self.out_file = tk.StringVar(value=str(self.value("files.output_file", "jobs.xlsx") or "jobs.xlsx"))
        self._folder_line(folder)

        if browser.available() and not browser.downloaded():
            eng = ttk.Frame(b)
            eng.grid(row=3, column=0, sticky="w", pady=(0, 10))
            ttk.Label(eng, text="A one-time download is required to read some career pages.").pack(side="left")
            ttk.Button(eng, text="Download now", command=lambda: CommandWindow(
                self, "Downloading", ["browser-install"])).pack(side="left", padx=8)

        self.note(b, EXCEL_SENTENCE).grid(row=4, column=0, sticky="ew", pady=(10, 0))
        running = self._check_running()
        if running:
            ttk.Label(b, text="A check is already running. You can save now and check again when it has finished.",
                      style="Note.TLabel").grid(row=5, column=0, sticky="w", pady=(6, 0))
        ttk.Button(self.bottom, text="Back", style="Plain.TButton", command=self.back).pack(side="left")
        self.check_btn = ttk.Button(self.bottom, text="Check companies now", style="Primary.TButton",
                                    command=lambda: self.finish(check=True))
        self.check_btn.pack(side="right")
        if running:
            self.check_btn.state(["disabled"])
        ttk.Button(self.bottom, text="Finish without checking", style="Plain.TButton",
                   command=lambda: self.finish(check=False)).pack(side="right", padx=8)
        self.collectors.append(lambda: sw.put(self.prof, ("files", "output_file"), self.out_file.get()))

    def _folder_line(self, frame):
        for w in frame.winfo_children():
            w.destroy()
        p = Path(self.out_file.get())
        if p.is_absolute() and p.parent.resolve() != self.data_dir.resolve():
            ttk.Label(frame, text=f"The job list is saved in {p.parent}").grid(row=0, column=0, sticky="w")
            row = ttk.Frame(frame)
            row.grid(row=1, column=0, sticky="w")
            link(row, "Choose another folder", lambda: self._choose_output(frame)).pack(side="left")
            ttk.Label(row, text="  ").pack(side="left")
            link(row, "Use my DArcane Careers folder", lambda: (self.out_file.set("jobs.xlsx"), self._folder_line(frame))).pack(side="left")
        else:
            ttk.Label(frame, text="The job list is saved in your DArcane Careers folder.").grid(row=0, column=0, sticky="w")
            row = ttk.Frame(frame)
            row.grid(row=1, column=0, sticky="w")
            link(row, "Choose another folder", lambda: self._choose_output(frame)).pack(side="left")
            ttk.Label(row, text="  for OneDrive, Google Drive or iCloud, to see it on your phone.", style="Note.TLabel").pack(side="left")
        if any(h in str(self.data_dir).lower() for h in sw.SYNC_HINTS):
            ttk.Label(frame, text="Your DArcane Careers folder is inside a synced folder. Syncing can damage jobhunt.db: "
                      "move that folder somewhere that is not synced.", style="Problem.TLabel",
                      wraplength=self.px(640)).grid(row=3, column=0, sticky="w", pady=(4, 0))

    def _choose_output(self, frame):
        folder = filedialog.askdirectory(parent=self.root, title="Folder for the job list", mustexist=True)
        if not folder:
            return
        target = Path(folder) / "jobs.xlsx"
        self.out_file.set("jobs.xlsx" if target.parent.resolve() == self.data_dir.resolve() else str(target))
        self._folder_line(frame)

    def _site_count(self):
        """Switched-on companies in the company list, or the starter list's size before there is one."""
        import sitetool
        path = sitetool.sites_path(self.profile_path, self.prof)
        try:
            if path.exists():
                return sitetool.check(path)[0]["enabled"]
            starter = paths.resource("starter", "sites.csv")
            return len([r for r in sitetool.read_csv(starter) if r.get("URL")]) if starter.exists() else 0
        except Exception:  # a damaged or open file: the number is only information
            return 0

    def finish(self, check):
        """Save, make the company list on a first launch, set the morning check, then check or go to Home."""
        import scheduler
        if not self.collect():
            return
        days = [d for d, v in enumerate(self.day_vars) if v.get()]
        if self.repeat_var.get():
            try:
                hour, minute = scheduler.parse_time(self.repeat_time.get())
            except ValueError as e:
                messagebox.showwarning("Please check the time", f"Please {e}.", parent=self.root)
                return
            if not days:
                messagebox.showwarning("Please choose a day", "Choose at least one day for the automatic check.", parent=self.root)
                return
            sw.put(self.prof, (SCHEDULE_KEY,), sw.CommentedMap({"days": sw.as_seq(days, "flow"), "time": f"{hour:02d}:{minute:02d}"}))
        first = self.first_run
        if not self.save():
            return
        self._make_sites()
        if self.repeat_var.get():
            self._schedule(hour, minute, days)
        else:
            self._unschedule()
        if first and not profiles.is_extra(self.profile_path):
            self._desktop_icon()
        db = self.data_dir / str(self.value("files.db_file", "jobhunt.db") or "jobhunt.db")
        then = (lambda code=0: (self.start_check("first" if self._never_checked() else "today"), self.show_home())) if check \
            else (lambda code=0: self.show_home())
        # A check re-scores everything itself when the settings changed, so the question is only for Finish without checking
        if not check and not first and self.saved_changes and db.exists() and self.ask_rescore():
            CommandWindow(self, "Updating the scores", ["--profile", str(self.profile_path), "rescore"], done=then)
            return
        then()

    def ask_rescore(self):
        """Update the scores of the jobs already found now, or at the next check? True = now."""
        import scheduler
        scheduled = bool(self.repeat_var.get()) if hasattr(self, "repeat_var") else bool(scheduler.status(self.profile_path))
        later = "No: Update the scores during my next scheduled run" if scheduled else "No: Update the scores during my next check"
        win = tk.Toplevel(self.root)
        win.title("Update the scores?")
        win.transient(self.root)
        win.resizable(False, False)
        answer = {"now": False}
        frame = ttk.Frame(win, padding=self.px(18))
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Update the scores of the jobs you already have?", style="Bold.TLabel").pack(anchor="w")
        for line in ["Your settings changed. The changes will be reflected in the Score column of your results.",
                     "Close the job list in Excel first if you update them now. It takes a minute or two."]:
            ttk.Label(frame, text=line, wraplength=self.px(460), justify="left").pack(anchor="w", pady=(8, 0))

        def pick(now):
            answer["now"] = now
            win.destroy()
        ttk.Button(frame, text="Yes, update the scores in my existing results", style="Primary.TButton",
                   command=lambda: pick(True)).pack(fill="x", pady=(16, 6))
        ttk.Button(frame, text=later, style="Plain.TButton", command=lambda: pick(False)).pack(fill="x")
        win.protocol("WM_DELETE_WINDOW", lambda: pick(False))
        win.update_idletasks()  # centre it over the main window
        x = self.root.winfo_rootx() + (self.root.winfo_width() - win.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - win.winfo_reqheight()) // 3
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.rescore_dialog = win
        win.grab_set()
        self.root.wait_window(win)
        return answer["now"]

    def _make_sites(self):
        """The company list from the starter list, the first time."""
        import sitetool
        path = sitetool.sites_path(self.profile_path, self.prof)
        starter = paths.resource("starter", "sites.csv")
        if not path.exists() and starter.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            sitetool.build_xlsx(starter, path)

    def _schedule(self, hour, minute, days=None):
        import scheduler
        try:
            scheduler.install(self.profile_path, hour, minute, days)
        except (RuntimeError, OSError) as e:
            messagebox.showerror("Automatic check not set up", f"The automatic check could not be set up: {e}\n\n"
                                 "You can still check from Home.", parent=self.root)

    def _unschedule(self):
        import scheduler
        try:
            if scheduler.status(self.profile_path):
                scheduler.remove(self.profile_path)
        except (RuntimeError, OSError):
            pass

    def _desktop_icon(self):
        """A DArcane Careers icon on the desktop after the first setup (the installer may have made it already)."""
        import shortcuts
        try:
            if not shortcuts.has_app_shortcut():
                shortcuts.make_app_shortcut(self.profile_path)
        except OSError as e:
            print(f"Desktop icon not made: {e}")

    # ---- saving and closing ---------------------------------------------------
    def _drop_unknown_countries(self):
        for key in ("countries_favored", "countries_excluded"):
            good, _bad = known_countries(self.value(key))
            if [str(x) for x in (self.value(key) or [])] != good:
                self.set_list(key, good)
        bonus = self.value("country_bonus") or {}
        fixed = {sw.canonical_country(str(k)): v for k, v in bonus.items() if sw.canonical_country(str(k))}
        if {str(k): v for k, v in bonus.items()} != fixed:
            sw.put(self.prof, ("country_bonus",), sw.CommentedMap(fixed))

    def _changes(self):
        diff = sw.changes(self.before, self.prof, DIFF_FIELDS)
        if sw.unticked_plain(self.before) != sw.unticked_plain(self.prof):
            diff.append("Words turned off (kept for later, not used)")
        if str(self.before.get(ROLE_KEY) or "") != str(self.prof.get(ROLE_KEY) or ""):
            diff.append("Role")
        return diff

    def unsaved(self):
        return not self.profile_path.exists() or bool(self._changes())

    def save(self):
        """Write the settings (the old file is backed up first). True when saved or nothing changed."""
        self._drop_unknown_countries()
        self.saved_changes = self.unsaved()
        if not self.saved_changes:
            return True
        sw.backup(self.profile_path)
        sw.save(self.prof, self.profile_path)
        self.before = sw.load(self.profile_path)
        self.first_run = False
        self.adding, self.return_to = False, None
        self._refresh_daily_run()
        return True

    def _refresh_daily_run(self):
        """A morning check set up by an older version keeps its old command; rewrite it so it uses the Day column."""
        import scheduler
        try:
            if scheduler.status(self.profile_path):
                scheduler.write_launcher(self.profile_path, (self.value(SCHEDULE_KEY) or {}).get("days"))
        except (RuntimeError, OSError):
            pass

    def close(self):
        if self.screen == "setup" and (not self.first_run or self.adding):  # the X on a return visit goes back to Home
            self.leave_setup()
            return
        if self.screen == "setup":
            try:
                self.collect()
            except Exception:
                traceback.print_exc()
            if self.unsaved():
                ans = messagebox.askyesnocancel("Save before closing?",
                                                "You have changes that are not saved. Save them before closing?", parent=self.root)
                if ans is None:
                    return
                if ans and not self.save():
                    return
        self.root.destroy()

    # ---- checks ----------------------------------------------------------------
    def _never_checked(self):
        import summary
        lr = summary.read_last_run(self.data_dir)
        return not lr or not summary._finished_of(lr)

    def _family_id(self):
        return family_of(self.cat, self.applied_preset)[0] if self.applied_preset else None

    def start_check(self, mode):
        """Start a check in the background: 'first' (the role's family, then today's companies), 'today' or 'all'.
        It keeps running if the window is closed."""
        args = ["--profile", str(self.profile_path), "run"]
        fam = self._family_id()
        if mode == "first" and fam:
            args += ["--family", fam]
        elif mode == "all":
            args += ["--all"]
        else:
            args += ["--today"]
        log = self.data_dir / "logs" / "check.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        extra = {"start_new_session": True} if not sys.platform.startswith("win") else {}
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(f"==== {datetime.now():%Y-%m-%d %H:%M:%S} {' '.join(args[2:])}\n")
            fh.flush()
            try:
                self.check_proc = subprocess.Popen(paths.self_command(*args), stdout=fh, stderr=subprocess.STDOUT,
                                                   stdin=subprocess.DEVNULL, cwd=str(self.data_dir),
                                                   env=dict(os.environ, PYTHONIOENCODING="utf-8"), **paths.no_window(), **extra)
            except OSError as e:
                messagebox.showerror("The check did not start", str(e), parent=self.root)
                self.check_proc = None

    def _check_running(self, info=None):
        if self.check_proc is not None and self.check_proc.poll() is None:
            return True
        if info is None:
            import summary
            lr = summary.read_last_run(self.data_dir) or {}
            if lr.get("state") != "running":
                return False
            try:
                age = (datetime.now() - datetime.fromisoformat(lr["started"])).total_seconds() / 3600
            except (KeyError, ValueError):
                return False
            return age < summary.RUNNING_STALE_HOURS
        return bool(info.get("running"))

    def _jobs_path(self):
        out = Path(str(self.value("files.output_file", "jobs.xlsx") or "jobs.xlsx"))
        return out if out.is_absolute() else self.data_dir / out

    # ---- Home ----------------------------------------------------------------
    def _nav(self, on):
        """The side links for Home, Company List, Help and About, with Close at the bottom."""
        side = self._side()
        for name, text, fn in [("home", "Home", self.show_home), ("companies", "Company List", self.show_companies),
                               ("help", "Help", self.show_help), ("about", "About", self.show_about)]:
            self._side_link(side, text, fn, on=name == on)
        return side

    def _close_button(self, bottom):
        """Close, at the bottom right, as in a standard Windows dialog box."""
        ttk.Button(bottom, text="Close", style="Plain.TButton", command=self.close).pack(side="right")

    def show_home(self):
        self._clear()
        self.screen = "home"
        self._nav("home")
        page = self._main()
        bottom = self._bottom()
        self._home_body(page, bottom)

    def _home_body(self, page, bottom):
        import summary
        info = summary.daily_summary(self._jobs_path(), self.data_dir, limit=HOME_ROWS)
        running = self._check_running(info)
        if info["last_finished"]:
            line = f"Last check finished {finished_text(info['last_finished'])}."
        else:
            line = "No check has run yet."
        self._heading(page, "Home", line + (" Open the job list, use View job, then set your status." if
                                            info["has_jobs_file"] else ""))
        body = ttk.Frame(page)
        body.grid(row=2, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        r = 0
        prow = ttk.Frame(body)
        prow.grid(row=r, column=0, sticky="ew", pady=(0, 10))
        r += 1
        ttk.Label(prow, text="Job profile:").pack(side="left")
        known = profiles.list_profiles(profiles.data_root(self.profile_path))
        names = [n for n, _ in known] or [self.profile_name()]
        self.profile_var = tk.StringVar(value=self.profile_name())
        box = ttk.Combobox(prow, textvariable=self.profile_var, values=names, state="readonly", width=30)
        box.pack(side="left", padx=6)
        box.bind("<<ComboboxSelected>>", lambda e: self.switch_profile(dict(known)[self.profile_var.get()]))
        ttk.Button(prow, text="Add a job profile", command=self.add_profile).pack(side="left", padx=(6, 0))
        banners = []
        if running:
            banners.append((NOTE_BG, TEXT, "A check is running",
                            "You can keep using the computer. Close the job list in Excel before it finishes, "
                            "or that day's rows cannot be saved."))
            if info["locked"]:
                banners.append((NOTE_BG, RED, "The job list is open in Excel",
                                "Close it so the check can save today's rows."))
        elif info["interrupted"] or info["failed"]:
            banners.append((WARN_BG, TEXT, "The last check did not finish", "Click Check again to start it again."))
        elif info["days_ago"] is not None and info["days_ago"] >= 2:
            banners.append((WARN_BG, TEXT, f"The last check was {info['days_ago']} days ago",
                            "Click Check again for today's jobs."))
        for bg, fg, title, text in banners:
            self.box(body, title, [text], bg=bg, fg=fg).grid(row=r, column=0, sticky="ew", pady=(0, 10))
            r += 1
        if not running and info["last_finished"]:
            cards = ttk.Frame(body)
            cards.grid(row=r, column=0, sticky="ew", pady=(0, 12))
            r += 1
            cards.columnconfigure(0, weight=1, uniform="cards")
            cards.columnconfigure(1, weight=1, uniform="cards")
            for i, (label, n) in enumerate([("Jobs marked New", info["new_count"]), ("Strong matches", info["strong_count"])]):
                c = tk.Frame(cards, background=CARD_BG, highlightthickness=1, highlightbackground="#DDDDDD")
                c.grid(row=0, column=i, sticky="ew", padx=(0, 12) if i == 0 else 0)
                tk.Label(c, text=label, font=self.font, fg=GREY, background=CARD_BG).pack(anchor="w", padx=14, pady=(10, 0))
                tk.Label(c, text=str(n), font=self.big, fg=TEXT, background=CARD_BG).pack(anchor="w", padx=14, pady=(0, 10))
            found = info.get("from_last_check") or 0
            self.note(body, f"The last check found {found} new job{'s' if found != 1 else ''}.").grid(
                row=r, column=0, sticky="ew", pady=(0, 8))
            r += 1
        if info["rows"]:
            body.rowconfigure(r, weight=1)
            panes = ttk.Panedwindow(body, orient="vertical")
            panes.grid(row=r, column=0, sticky="nsew")
            r += 1
            holder = ttk.Frame(panes)
            holder.columnconfigure(0, weight=1)
            holder.rowconfigure(0, weight=1)
            panes.add(holder, weight=3)
            panes.add(ttk.Frame(panes, height=self.px(20)), weight=1)  # drag the line between them to resize the list
            self.home_table = ttk.Treeview(holder, columns=("match", "title", "company", "status"), show="headings",
                                           height=min(10, len(info["rows"])), selectmode="browse")
            bar = ttk.Scrollbar(holder, orient="vertical", command=self.home_table.yview)
            self.home_table.configure(yscrollcommand=bar.set)
            bar.grid(row=0, column=1, sticky="ns")
            self._drag_to_scroll(self.home_table)
            for col, text, w in [("match", "Match", 90), ("title", "Title", 330), ("company", "Company", 200), ("status", "Status", 90)]:
                self.home_table.heading(col, text=text, anchor="w")
                self.home_table.column(col, width=self.px(w), anchor="w", stretch=col in ("title", "company"))
            self.home_urls = {}
            for row in info["rows"]:
                iid = self.home_table.insert("", "end", values=(row["match"], row["title"], row["company"], row["status"]))
                self.home_urls[iid] = row.get("url")
            self.home_table.bind("<Double-1>", lambda e: self._open_job())
            self.home_table.grid(row=0, column=0, sticky="nsew")
            shown = len(info["rows"])
            self.note(holder, f"Showing {shown} job{'s' if shown != 1 else ''} marked New. Open the job list for all jobs. "
                      "Double-click a job to open it; scroll, or drag the list, to see more. Drag the line below the "
                      "list to make it taller or shorter.").grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        elif not info["has_jobs_file"]:
            self.note(body, "Your job list appears here after the first check.").grid(row=r, column=0, sticky="ew")
        elif not running:
            self.note(body, "No jobs are marked New right now.").grid(row=r, column=0, sticky="ew")

        ttk.Label(bottom, text="*Be sure to check your Company List and update if necessary.", style="Note.TLabel").pack(
            side="top", anchor="w", pady=(0, 6))
        ttk.Button(bottom, text="Change what I look for", style="Plain.TButton",
                   command=lambda: self.show_setup(0)).pack(side="left")
        self._close_button(bottom)
        self.open_btn = ttk.Button(bottom, text="Open job list", style="Primary.TButton", command=self.open_jobs)
        self.open_btn.pack(side="right", padx=(0, 8))
        if not info["has_jobs_file"]:
            self.open_btn.state(["disabled"])
        self.again_btn = ttk.Button(bottom, text="Check again", style="Plain.TButton", command=self.check_again)
        self.again_btn.pack(side="right", padx=8)
        if running:
            self.again_btn.state(["disabled"])
        self.home_info = info
        self.after_id = self.root.after(15000 if running else 60000, self._refresh_home)

    def _drag_to_scroll(self, tree):
        """Press on the list and drag up or down to scroll it (a click without moving still selects)."""
        state = {}

        def press(e):
            state["y"] = e.y

        def move(e):
            if "y" not in state:
                return
            rows = int((state["y"] - e.y) / max(1, self.px(20)))
            if rows:
                tree.yview_scroll(rows, "units")
                state["y"] = e.y
        tree.bind("<ButtonPress-1>", press, add="+")
        tree.bind("<B1-Motion>", move, add="+")
        tree.bind("<ButtonRelease-1>", lambda e: state.clear(), add="+")

    def _refresh_home(self):
        self.after_id = None
        if self.screen == "home":
            self.show_home()

    def _open_job(self):
        sel = self.home_table.selection()
        url = self.home_urls.get(sel[0]) if sel else None
        if url:
            import webbrowser
            webbrowser.open(str(url))

    def open_jobs(self):
        path = self._jobs_path()
        if not path.exists():
            messagebox.showinfo("No job list yet", "Your job list is made by the first check.", parent=self.root)
            return
        self._open(path)

    def check_again(self):
        if self._check_running():
            return
        self.start_check("first" if self._never_checked() else "today")
        self.show_home()

    # ---- Company list ----------------------------------------------------------------
    def show_companies(self):
        import sitetool
        self._clear()
        self.screen = "companies"
        self._nav("companies")
        page = self._main()
        self._heading(page, "Company List", "These are the company career pages a check reads.")
        body = ttk.Frame(page)
        body.grid(row=2, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1, uniform="sites")
        body.columnconfigure(1, weight=1, uniform="sites")
        path = sitetool.sites_path(self.profile_path, self.prof)
        if not path.exists():
            self._make_sites()
        if not path.exists():
            starter = None
            ttk.Label(body, text="There is no company list yet.").grid(row=0, column=0, sticky="w")
            ttk.Button(body, text="Start with an empty list", command=lambda: self._new_sites(path, starter)).grid(
                row=1, column=0, sticky="w", pady=6)
            return
        try:
            summary, problems = sitetool.check(path)
            text = f"{summary['enabled']} of {summary['rows']} companies are switched on."
        except Exception as e:  # a damaged file
            summary, problems, text = None, [], f"The company list could not be read: {e}"
        self.note(body, text).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))

        left = ttk.Frame(body)
        left.grid(row=1, column=0, sticky="new", padx=(0, 24))
        ttk.Label(left, text="Change the list in Excel", style="Bold.TLabel").pack(anchor="w")
        for line in ["1. Click Open in Excel.",
                     "2. Add, change or remove rows. To pause a company, type N in its first column.",
                     "3. Save the file, then close Excel.",
                     "4. Click Check the list to look for mistakes.",
                     "The Day column sets which days a company is checked, e.g. Mon or Weekdays (blank = every day)."]:
            autowrap(ttk.Label(left, text=line, justify="left")).pack(anchor="w", fill="x")
        bb = ttk.Frame(left)
        bb.pack(anchor="w", pady=6)
        ttk.Button(bb, text="Open in Excel", command=lambda: self._open(path)).pack(side="left")
        ttk.Button(bb, text="Check the list", command=lambda: self._check_sites(path)).pack(side="left", padx=6)
        ttk.Button(left, text="Start over with a new list...", command=lambda: self._start_sites_over(path)).pack(
            anchor="w", pady=(12, 0))
        self.note(left, "Your current list is kept in the backups folder.").pack(anchor="w", fill="x")

        right = ttk.Frame(body)
        right.grid(row=1, column=1, sticky="new")
        ttk.Label(right, text="Add a company", style="Bold.TLabel").pack(anchor="w")
        for line in ["1. Paste the address of the company's careers page (the page that lists its jobs).",
                     "2. Check the company name, then click Check and add."]:
            autowrap(ttk.Label(right, text=line, justify="left")).pack(anchor="w", fill="x")
        form = ttk.Frame(right)
        form.pack(anchor="w", pady=6, fill="x")
        form.columnconfigure(1, weight=1)
        self.site_url, self.site_company = tk.StringVar(), tk.StringVar()
        ttk.Label(form, text="Careers page:").grid(row=0, column=0, sticky="w")
        url_entry = ttk.Entry(form, textvariable=self.site_url)
        url_entry.grid(row=0, column=1, sticky="ew", padx=6, pady=2)
        ttk.Label(form, text="Company name:").grid(row=1, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.site_company).grid(row=1, column=1, sticky="ew", padx=6, pady=2)

        def guess(*_):
            if self.site_url.get().strip() and not self.site_company.get().strip():
                self.site_company.set(sitetool.guess_company(self.site_url.get().strip()))
        url_entry.bind("<FocusOut>", guess)
        self.add_site_btn = ttk.Button(right, text="Check and add", command=lambda: self._add_site(path))
        self.add_site_btn.pack(anchor="w")

        ttk.Label(right, text="More", style="Bold.TLabel").pack(anchor="w", pady=(16, 0))
        left = right
        for text, hint, cmd in [
                ("Check everything now", "Reads every company now, not just today's. It can take several hours.",
                 lambda: (self.start_check("all"), self.show_home())),
                ("Balance the week", "Spreads the companies evenly over the days of the week. Close Excel first.",
                 lambda: CommandWindow(self, "Balancing the week", ["--profile", str(self.profile_path), "balance-days"],
                                       done=lambda c: self.show_companies())),
        ]:
            row = ttk.Frame(left)
            row.pack(anchor="w", fill="x", pady=(4, 0))
            ttk.Button(row, text=text, command=cmd).pack(anchor="w")
            autowrap(ttk.Label(row, text=hint, style="Note.TLabel", justify="left")).pack(anchor="w", fill="x")
        fam_id, fam_name = family_of(self.cat, self.applied_preset) if self.applied_preset else (None, None)
        if fam_id:
            row = ttk.Frame(left)
            row.pack(anchor="w", fill="x", pady=(4, 0))
            ttk.Button(row, text=f"Switch on companies for {fam_name}", command=lambda: CommandWindow(
                self, "Switching on companies", ["--profile", str(self.profile_path), "apply-family", fam_id],
                done=lambda c: self.show_companies())).pack(anchor="w")
            autowrap(ttk.Label(row, text="Switches on the included companies that suit your role's family. Close Excel first.",
                               style="Note.TLabel", justify="left")).pack(anchor="w", fill="x")

        ttk.Label(body, text="Messages", style="Bold.TLabel").grid(row=2, column=0, columnspan=2, sticky="w", pady=(14, 2))
        self.site_msgs = tk.Text(body, height=6, wrap="word", font=self.font)
        self.site_msgs.grid(row=3, column=0, columnspan=2, sticky="nsew")
        body.rowconfigure(3, weight=1)
        if summary is not None:
            self._site_message(f"{len(problems)} problem(s) found in the list. Click Check the list to see them."
                               if problems else "No problems found in the list.")
        bottom = self._bottom()
        ttk.Button(bottom, text="Back to Home", style="Plain.TButton", command=self.show_home).pack(side="left")
        self._close_button(bottom)

    def _site_message(self, text):
        self.site_msgs.configure(state="normal")
        self.site_msgs.insert("end", text + "\n")
        self.site_msgs.see("end")
        self.site_msgs.configure(state="disabled")

    def _new_sites(self, path, starter):
        import sitetool
        import xlsxio
        path.parent.mkdir(parents=True, exist_ok=True)
        if starter:
            sitetool.build_xlsx(starter, path)
        else:
            xlsxio.write_sites_template(path)
        self.show_companies()

    def _start_sites_over(self, path):
        if not messagebox.askyesno("Start over with a new list?",
                                   "Your current list is copied to the backups folder first, so nothing is lost. Then "
                                   "you choose the included list or an empty one.\n\nClose the company list in Excel first. "
                                   "Continue?", parent=self.root):
            return
        backup = sw.backup(path)
        try:
            path.unlink()
        except OSError:
            messagebox.showwarning("The list is open", "The company list is open in Excel. Save and close it, then try again.",
                                   parent=self.root)
            return
        starter = paths.resource("starter", "sites.csv")
        use_starter = starter.exists() and messagebox.askyesno(
            "Which list?", "Start with the included list of company career pages? Choose No for an empty list.\n\n"
            f"Your previous list is in {backup}", parent=self.root)
        self._new_sites(path, starter if use_starter else None)

    def _check_sites(self, path):
        import sitetool
        try:
            summary, problems = sitetool.check(path)
        except Exception as e:  # e.g. a damaged file
            self._site_message(f"Could not read the list: {e}")
            return
        self._site_message(f"Checked {datetime.now():%H:%M}: {summary['rows']} companies ({summary['enabled']} switched on).")
        if not problems:
            self._site_message("No problems found.")
        for p in problems[:50]:
            self._site_message(f"  - {p}")
        if len(problems) > 50:
            self._site_message(f"  ... and {len(problems) - 50} more")

    def _add_site(self, path):
        import sitetool
        url = self.site_url.get().strip()
        if not url:
            self._site_message("Paste a careers page address first.")
            return
        if not self.site_company.get().strip():
            self.site_company.set(sitetool.guess_company(url))
        self.add_site_btn.configure(state="disabled")
        self._site_message(f"Checking {url} ... (needs internet, a few seconds)")
        result = {}

        def work():
            result["found"], result["message"] = sitetool.detect(url)

        def wait():
            if t.is_alive():
                self.root.after(200, wait)
                return
            self.add_site_btn.configure(state="normal")
            self._site_message("  " + result.get("message", ""))
            if result.get("found") == "generic":
                self._site_message("  No known job platform was found. DArcane Careers will read the page directly. If no "
                                   "jobs show up after a check, open the list in Excel and set Type to playwright for it.")
            company = self.site_company.get().strip()
            try:
                tab, row = sitetool.add(path, company, url, "Auto")
                self._site_message(f"Added {company} ({tab} row {row}). Its jobs appear after the next check.")
                self.site_url.set("")
                self.site_company.set("")
            except sitetool.SitesLocked:
                self._site_message("The company list is open in Excel. Save and close it, then click Check and add again.")
            except ValueError as e:
                self._site_message(f"Not added: {e}")
        t = threading.Thread(target=work, daemon=True)
        t.start()
        self.root.after(200, wait)

    # ---- Help and About --------------------------------------------------------------
    def _text_screen(self, name, title, sentence, sections, extra=None):
        self._clear()
        self.screen = name
        self._nav(name)
        page = self._main()
        self._heading(page, title, sentence)
        page.rowconfigure(2, weight=1)
        sf = ScrollFrame(page, height=self.px(300))
        sf.grid(row=2, column=0, sticky="nsew")
        inner = sf.inner
        inner.columnconfigure(0, weight=1)
        r = 0
        for head, lines in sections:
            ttk.Label(inner, text=head, style="Bold.TLabel").grid(row=r, column=0, sticky="w", pady=(0, 2))
            r += 1
            for line in lines:
                autowrap(ttk.Label(inner, text=line, justify="left")).grid(row=r, column=0, sticky="ew")
                r += 1
            ttk.Frame(inner, height=self.px(10)).grid(row=r, column=0)
            r += 1
        if extra:
            extra(inner, r)
        bottom = self._bottom()
        ttk.Button(bottom, text="Back to Home", style="Plain.TButton", command=self.show_home).pack(side="left")
        self._close_button(bottom)

    def show_help(self):
        import webbrowser

        def extra(inner, r):
            row = ttk.Frame(inner)
            row.grid(row=r, column=0, sticky="w", pady=(4, 0))
            ttk.Button(row, text="Open my DArcane Careers folder",
                       command=lambda: self._open(profiles.data_root(self.profile_path))).pack(side="left")
            ttk.Button(row, text="Read the full user guide", command=self._guide).pack(side="left", padx=8)
            link(inner, "Report a problem or ask a question", lambda: webbrowser.open(REPO_URL + "/issues")).grid(
                row=r + 1, column=0, sticky="w", pady=(10, 0))
        self._text_screen("help", "Help", "How DArcane Careers works, in short.", [
            ("What a check does", ["A check reads the career pages of the companies in your company list, finds the jobs "
                                   "that match your role, and adds them to your job list (jobs.xlsx). Home shows "
                                   "how many are marked New and which match best."]),
            ("How long it takes", ["A check reads each company in turn and can take a few hours. You can keep using the "
                                   "computer, or close this window: the check keeps going. Each day it reads that day's "
                                   "share of the companies, so the whole list is covered over the week."]),
            ("Job profiles", ["Each job profile is a separate search, such as Admin or Data analyst, with its own role, "
                              "job match, location and schedule, and its own job list (jobs - <name>.xlsx). All job "
                              "profiles share the Company List. Click Add a job profile on Home to make one, then pick it "
                              "in the Job profile list to see its jobs. Each job profile checks the companies on its own, "
                              "so two profiles take about twice as long: give them different times in Scheduling."]),
            ("Scheduling", ["Choose Check automatically, then the days and a time. On a schedule that skips days, such as "
                            "Mon, Wed and Fri, each check also reads the companies set for the days skipped before it, "
                            "so every company is still covered."]),
            ("Close Excel first", ["The check saves its rows when it finishes. If the job list is open in Excel then, that "
                                   "day's rows go to jobs_latest.xlsx instead. Close the job list before a check finishes."]),
            ("Your job list", ["Open it from Home. Home shows up to 50 jobs marked New; the job list has them all. Use "
                               "View job to read a posting, then set Status: New, Interested, Applied, Interviewing, "
                               "Offer, Not applying or Closed. Match is Strong, Possible or Low."]),
            ("Where your files are", [f"Your files are in {profiles.data_root(self.profile_path)}: the Company List "
                                      "(sites.xlsx), and your first job profile's settings and job list. Other job "
                                      "profiles each have a folder in its profiles folder."]),
            ("Pausing a company", ["Open Company List, click Open in Excel, and type N in the company's first column. "
                                   "Save and close Excel. Type Y to switch it back on."]),
            ("License", ["DArcane Careers is free software under the GNU General Public License v3, provided WITHOUT ANY "
                         "WARRANTY. It reads public career pages. You are responsible for using it in line with each "
                         "site's terms, and for keeping the polite request delays switched on."]),
        ], extra=extra)

    def show_about(self):
        import webbrowser
        attribution = paths.resource("profiles", "presets", "ATTRIBUTION.txt")
        try:
            onet = attribution.read_text(encoding="utf-8").strip()
        except OSError:
            onet = ""
        version = self._version()

        def extra(inner, r):
            link(inner, "DArcane Careers on GitHub", lambda: webbrowser.open(REPO_URL)).grid(row=r, column=0, sticky="w")
        sections = [("DArcane Careers" + (f" {version}" if version else ""),
                     ["Finds jobs that fit you on company career pages and keeps them in a job list you own."]),
                    ("License", ["Free software under the GNU General Public License v3, provided WITHOUT ANY WARRANTY, "
                                 "without even the implied warranty of merchantability or fitness for a particular purpose."]),
                    ("Logo and images", ["The DArcane logo, badge and help images are the property of Dynamic Arc Group "
                                         "and are not covered by the GPL."])]
        if onet:
            sections.append(("Career data", [onet]))
        self._text_screen("about", "About", "Version, license and credits.", sections, extra=extra)

    def _guide(self):
        """The user guide: the copy installed with the program if there is one, otherwise the guide on GitHub."""
        local = Path(sys.executable).parent / "docs" / "DArcane-Careers-User-Guide.pdf"
        if getattr(sys, "frozen", False) and local.exists():
            self._open(local)
        else:
            import webbrowser
            webbrowser.open(GUIDE_URL)

    # ---- odds and ends ----------------------------------------------------------
    def _open(self, path):
        import sitetool
        path = Path(path)
        try:
            if not path.suffix:  # a folder: make sure it exists before opening it
                path.mkdir(parents=True, exist_ok=True)
            sitetool.open_file(path)
        except OSError as e:
            messagebox.showerror("Could not open it", f"{e}\n\nOpen it yourself: {path}", parent=self.root)

    def _wheel(self, e):
        w = self.root.winfo_containing(e.x_root, e.y_root)
        while w is not None and not hasattr(w, "scroll_owner"):
            w = w.master
        if w is not None:
            step = 1 if (getattr(e, "num", 0) == 5 or getattr(e, "delta", 0) < 0) else -1
            w.scroll_owner.scroll(step)

    def _error(self, exc, value, tb):
        log = self.data_dir / "logs" / "setup-errors.log"
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "a", encoding="utf-8") as fh:
                fh.write(f"==== {datetime.now():%Y-%m-%d %H:%M:%S}\n{''.join(traceback.format_exception(exc, value, tb))}\n")
        except OSError:
            pass
        messagebox.showerror("Something went wrong", f"{value}\n\nThe details are in {log}. "
                             "If it keeps happening, please report it on GitHub (see Help).", parent=self.root)

    def run(self):
        self.root.mainloop()


def main(profile_path=None, start="setup"):
    """start: 'setup' (the four steps), 'home' (Home) or 'auto' (Setup on a first launch, else Home)."""
    profile_path = Path(profile_path or paths.default_profile())
    _log_without_console(profile_path.parent)
    app = SetupApp(profile_path, start=start)
    if os.environ.get("DARCANE_SETUP_SMOKE"):  # used by the automated build checks: open, report, close
        app.root.after(1500, lambda: (print("Setup window opened", flush=True), app.root.destroy()))
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None))
