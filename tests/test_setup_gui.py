"""Tests for the Setup window (setup_gui.py). The window tests are skipped where no screen is available."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
try:
    import tkinter as tk

    import setup_gui as g
except ImportError:  # Python built without Tk
    g = None
import geo  # noqa: E402
import setup_wizard as sw  # noqa: E402
import yaml  # noqa: E402

HAS_SCREEN = bool(g) and g.can_open()
ASSETS = ROOT / "app" / "assets"


class Icon(unittest.TestCase):
    """The badge is the program's icon: on the two Windows programs, the installer, shortcuts and the Setup window."""

    def test_icon_file_has_every_windows_size(self):
        import struct
        data = (ASSETS / "darcane.ico").read_bytes()
        reserved, kind, count = struct.unpack_from("<HHH", data, 0)
        self.assertEqual((reserved, kind), (0, 1), "darcane.ico is not an icon file")
        sizes = {data[6 + 16 * i] or 256 for i in range(count)}
        self.assertTrue({16, 24, 32, 48, 256} <= sizes, sizes)

    def test_build_files_use_the_icon(self):
        self.assertTrue((ASSETS / "darcane.png").exists())
        spec = (ROOT / "installer" / "darcane.spec").read_text(encoding="utf-8")
        self.assertIn('os.path.join(APP, "assets", "darcane.ico")', spec)
        self.assertEqual(spec.count("icon=ICON"), 2, "both programs get the icon")
        self.assertIn('(os.path.join(APP, "assets"), "assets")', spec, "the Setup window needs the icon files")
        iss = (ROOT / "installer" / "darcane.iss").read_text(encoding="utf-8")
        self.assertIn("SetupIconFile=..\\app\\assets\\darcane.ico", iss)

    def test_logo_files_are_in_place(self):
        """The logo, wizard and badge pictures that the Setup window, installer, README and guide use."""
        import re
        for name in ("wordmark.png", "wordmark@2x.png", "help.png", "help@2x.png"):
            self.assertTrue((ASSETS / name).exists(), name)
        for name in ("darcane-logo.png", "help.png"):
            self.assertTrue((ROOT / "docs" / "images" / name).exists(), name)
        iss = (ROOT / "installer" / "darcane.iss").read_text(encoding="utf-8")
        images = re.findall(r"images\\([\w-]+\.bmp)", iss)
        self.assertEqual(len(images), 6, "three sizes each of the side panel and the small image")
        for name in images:
            self.assertTrue((ROOT / "installer" / "images" / name).exists(), name)


@unittest.skipUnless(g, "Python has no Tk here")
class Helpers(unittest.TestCase):
    def test_every_country_is_in_exactly_one_region(self):
        groups = g.country_groups()
        listed = [c for cs in groups.values() for c in cs]
        self.assertEqual(sorted(listed), sorted(geo.GEO))
        self.assertEqual(len(listed), len(set(listed)))
        self.assertNotIn("Other", groups, "a country in geo.py has no region")

    def test_region_names_and_order(self):
        groups = g.country_groups()
        self.assertEqual(list(groups)[:4], ["North America", "Latin America", "European Union", "Europe (non-EU)"])
        self.assertIn("United Kingdom", groups["Europe (non-EU)"])
        self.assertIn("Ireland", groups["European Union"])
        self.assertIn("India", groups["South & Central Asia"])
        self.assertIn("Thailand", groups["Southeast Asia"])
        self.assertIn("Taiwan", groups["East Asia"])
        self.assertEqual(groups["North America"], ["Canada", "United States"])

    def test_renamed_and_split_countries(self):
        groups = g.country_groups()
        self.assertIn("Türkiye", groups["Europe (non-EU)"])
        self.assertTrue({"China", "Hong Kong SAR", "Macao SAR", "Taiwan"} <= set(groups["East Asia"]))
        self.assertEqual(sw.canonical_country("turkey"), "Türkiye")
        self.assertEqual(sw.canonical_country("hong kong"), "Hong Kong SAR")
        self.assertEqual(len([c for cs in groups.values() for c in cs]), 197)

    def test_clean_list(self):
        self.assertEqual(g.clean_list(["  Data   Analyst ", "data analyst", "", "- Pricing Analyst", ".NET", "C++"]),
                         ["Data Analyst", "Pricing Analyst", ".NET", "C++"])

    def test_known_countries(self):
        good, bad = g.known_countries(["uk", "United Kingdom", "Holland", "Narnia"])
        self.assertEqual(good, ["United Kingdom", "Netherlands"])
        self.assertEqual(bad, ["Narnia"])


@unittest.skipUnless(HAS_SCREEN, "no screen for the window")
class Window(unittest.TestCase):
    """The four setup steps, the daily home, the company list, Help and About. Nothing here starts a real check,
    changes the real schedule or puts an icon on the real desktop."""

    BANNED = ["career type", "tracker", "tick", "untick", "delete unticked", "points", "stretch",
              "cost points", "sites list", "enabled", "playwright"]

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.profile = self.tmp / "profile.yaml"
        self.patches = [mock.patch.object(g.messagebox, name, return_value=True)
                        for name in ("askyesno", "showinfo", "showwarning", "showerror", "askyesnocancel")]
        import scheduler
        import shortcuts
        self.checks = []
        self.patches += [
            mock.patch.object(g.SetupApp, "start_check", lambda app, mode: self.checks.append((mode, app._family_id()))),
            mock.patch.object(shortcuts, "has_app_shortcut", return_value=False),
            mock.patch.object(shortcuts, "make_app_shortcut", side_effect=lambda p: self.checks.append(("icon", None))),
            mock.patch.object(scheduler, "status", return_value=None),
            mock.patch.object(scheduler, "install", side_effect=lambda p, h, m, days=None: self.checks.append(
                ("schedule", f"{h:02d}:{m:02d}" + ("" if days is None or len(days) == 7 else " " + ",".join(map(str, days)))))),
            mock.patch.object(scheduler, "remove"),
        ]
        for p in self.patches:
            p.start()
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        try:
            self.root.destroy()
        except tk.TclError:
            pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def app(self, start="auto"):
        a = g.SetupApp(self.profile, root=self.root, start=start)
        self.root.update_idletasks()
        return a

    def widgets(self, kind, top=None):
        out, todo = [], [top or self.root]
        while todo:
            w = todo.pop()
            if isinstance(w, kind):
                out.append(w)
            todo.extend(w.winfo_children())
        return out

    def texts(self):
        out = []
        for w in self.widgets((tk.Label, g.ttk.Label, g.ttk.Button, g.ttk.Checkbutton, g.ttk.Radiobutton)):
            try:
                out.append(str(w.cget("text")))
            except tk.TclError:
                pass
        return [t for t in out if t]

    def button(self, text):
        return next(b for b in self.widgets(g.ttk.Button) if b.cget("text") == text)

    def saved(self):
        return yaml.safe_load(self.profile.read_text(encoding="utf-8"))

    def finished_check(self, rows=()):
        import summary
        from openpyxl import Workbook
        summary.start_run(self.tmp, "today")
        summary.finish_run(self.tmp, sites_checked=12, new_jobs=len(rows))
        wb = Workbook()
        ws = wb.active
        ws.title = "Jobs"
        ws.append(["Match", "Score", "Status", "Title", "Company", "View job"])
        for r in rows:
            ws.append(list(r))
        wb.save(self.tmp / "jobs.xlsx")

    # ---- first launch ----------------------------------------------------------------
    def test_first_launch_is_four_steps_with_the_first_role_chosen(self):
        a = self.app()
        self.assertEqual(a.screen, "setup")
        self.assertEqual(self.root.title(), "DArcane Careers", "no version number in the title")
        self.assertEqual([lab.cget("text") for lab in a.nav], ["1. Role", "2. Job Match", "3. Location", "4. Scheduling"])
        first = a.cat["families"][0]
        self.assertEqual(a.family_list.get(0), first["name"])
        self.assertEqual(a.family_list.get("end"), "Custom / Start from scratch", "Custom is pinned at the bottom")
        self.assertEqual(a.family_list.curselection(), (0,))
        self.assertEqual(a.role_choice.get(), str(Path(first["roles"][0]["file"])))
        self.assertNotIn("Keep my current settings", self.texts(), "only on a return visit")
        for t in self.texts():
            self.assertNotIn("GNU", t, "no license text on the role step")
            self.assertNotIn(str(self.tmp), t, "no disk path on the role step")
        self.assertFalse([b for b in self.widgets(g.ttk.Button) if b.cget("text") == "Save"], "no Save button")

    def test_first_launch_through_to_finish_without_checking(self):
        a = self.app()
        lab = next(i for i, (name, _) in enumerate(a.families) if name == "Laboratory")
        a.family_list.selection_clear(0, "end")
        a.family_list.selection_set(lab)
        a._pick_family()
        a.role_list.selection_set(list(a.role_list.get(0, "end")).index("Genetics and genomics laboratory"))
        a._pick_role()
        a.next()
        a.next()
        self.assertEqual(a.current, 2)
        a.fav_picker.vars["Canada"].set(True)
        a.next()
        self.assertEqual(a.current, 3)
        self.assertEqual(a.repeat_time.get(), "04:00", "the morning check defaults to 4 AM")
        a.repeat_var.set(True)
        a.repeat_time.set("6:45")
        self.button("Finish without checking").invoke()
        prof = self.saved()
        self.assertEqual(prof["setup_role"], "laboratory--genetics-genomics-lab")
        self.assertIn("Cytogenetic Technologist", prof["target_titles"])
        self.assertEqual(prof["countries_favored"], ["Canada"])
        self.assertTrue(prof["accept_remote"])
        self.assertTrue({"worldwide", "anywhere"} <= set(prof["locations_ok"]))
        self.assertTrue((self.tmp / "sites.xlsx").exists(), "the company list is made from the included list")
        self.assertIn(("schedule", "06:45"), self.checks)
        self.assertIn(("icon", None), self.checks, "a DArcane Careers icon on the desktop")
        self.assertFalse([c for c in self.checks if c[0] in ("first", "today", "all")], "no check was started")
        self.assertEqual(a.screen, "home")
        self.assertIn("No check has run yet.", self.texts())

    def test_check_companies_now_starts_the_first_check_for_the_family(self):
        a = self.app()
        a.go(2)
        a.fav_picker.vars["United States"].set(True)
        a.go(3)
        self.button("Check companies now").invoke()
        fam = a.cat["families"][0]["id"]
        self.assertIn(("first", fam), self.checks)
        self.assertEqual(a.screen, "home")
        self.assertTrue(self.profile.exists())

    def test_where_you_can_work_needs_a_country_or_no_country_limit(self):
        a = self.app()
        a.go(2)
        a.open_var.set(False)
        a.next()
        self.assertEqual(a.current, 2, "stays on the step")
        self.assertEqual(a.where_problem.cget("text"), g.NO_COUNTRIES)
        a.open_var.set(True)
        a.next()
        self.assertEqual(a.current, 3)

    def test_more_location_options_are_closed_and_keep_their_settings(self):
        a = self.app()
        a.go(2)
        fold = next(w for w in self.widgets(g.Fold))
        self.assertFalse(fold.opened)
        self.assertFalse(fold.body.winfo_ismapped())
        a.fav_picker.vars["Portugal"].set(True)
        a.exc_picker.vars["China"].set(True)
        a.points.add_row("Portugal", 8)
        a.points.add_row("Spain", 0)
        a.open_var.set(False)
        a.next()
        self.assertEqual(a.value("countries_excluded"), ["China"])
        self.assertEqual(dict(a.value("country_bonus")), {"Portugal": 8})
        self.assertFalse({"worldwide", "anywhere"} & {w.lower() for w in a.items("locations_ok")})

    def test_countries_included_are_locked_in_leave_out(self):
        self.profile.write_text(sw.dump(sw.new_profile()), encoding="utf-8")
        prof = sw.load(self.profile)
        sw.put(prof, ("countries_favored",), sw.as_seq(["Canada"]))
        self.profile.write_text(sw.dump(prof), encoding="utf-8")
        a = self.app(start="setup")
        a.go(2)
        self.assertIn("Canada", a.exc_picker.locked)
        a.exc_picker._set_all(True)
        self.assertNotIn("Canada", a.exc_picker.values())

    # ---- what a match is -----------------------------------------------------------
    def test_chips_turn_off_and_on_and_paste_adds(self):
        a = self.app()
        a.go(1)
        titles = a._titles_chips
        first = titles.items[0][0]
        titles.flip(titles.items[0])
        self.assertNotIn(first, titles.values())
        self.assertIn(first, titles.off_values())
        added = titles.add_text("Lab Manager, Lab Manager\n  QC Analyst ;")
        self.assertEqual(added, 2)
        self.assertGreater(len(titles.items), 10)
        self.assertTrue(titles.expanded, "a list longer than the short set is shown in full after adding")
        a.go(0)
        self.assertNotIn(first, a.value("target_titles"))
        self.assertIn(first, sw.unticked(a.prof, "target_titles"), "kept for later, not used")
        self.assertIn("QC Analyst", a.value("target_titles"))

    def test_job_match_shows_skills_and_marks_chips(self):
        a = self.app()
        a.go(1)
        heads = [w.cget("text") for w in self.widgets(g.ttk.Label) if w.cget("style") == "Bold.TLabel"]
        for h in ("Job titles to look for", "Key skills", "Nice-to-have skills", "Hide a job that says",
                  "Minimum yearly pay in USD"):
            self.assertIn(h, heads)
        self.assertNotIn("Search words for big employers' job sites", heads)
        self.assertIn("Job Match", self.texts(), "the heading matches the step name")
        titles = a._titles_chips
        chip = titles.items[0][2]
        self.assertTrue(chip.cget("text").endswith("\u00d7"), "a chip that is on shows x")
        titles.flip(titles.items[0])
        chip = titles.items[0][2]
        self.assertTrue(chip.cget("text").endswith("+"), "a chip that is off is grey and shows +")
        self.assertEqual(chip.cget("foreground"), g.GREY)
        titles.flip(titles.items[0])
        self.assertIn(titles.items[0][0], titles.values(), "and comes back on")

    def test_every_family_has_at_least_two_roles(self):
        for fam in g.catalog()["families"]:
            self.assertGreaterEqual(len(fam["roles"]), 2, fam["name"])

    def test_chips_are_in_alphabetical_order(self):
        a = self.app()
        a.go(1)
        for c in self.widgets(g.ChipList):
            texts = [t for t, _, _ in c.items]
            self.assertEqual(texts, sorted(texts, key=lambda t: (g._sort_key(t), t)))
        a._titles_chips.add_text("aardvark Analyst")
        self.assertEqual(a._titles_chips.items[0][0], "aardvark Analyst", "a new item goes into its place")
        a.go(0)
        saved = list(a.value("target_titles"))
        self.assertEqual(saved, sorted(saved, key=lambda t: (g._sort_key(t), t)))

    def test_countries_run_alphabetically_down_the_columns(self):
        a = self.app()
        a.go(2)
        picker = a.fav_picker
        region = next(r for r, cs in picker.groups.items() if len(cs) >= 9)
        picker.listbox.selection_clear(0, "end")
        picker.listbox.selection_set(picker.regions.index(region))
        picker._show(region)
        boxes = sorted(self.widgets(g.ttk.Checkbutton, picker.box.inner),
                       key=lambda w: (int(w.grid_info()["column"]), int(w.grid_info()["row"])))
        names = [w.cget("text").split("  (")[0] for w in boxes]
        self.assertEqual(names, picker.groups[region], "down the first column, then the next")
        first_col = [w for w in boxes if int(w.grid_info()["column"]) == 0]
        self.assertGreater(len(first_col), 1)

    def test_job_match_sentence(self):
        a = self.app()
        a.go(1)
        self.assertTrue(any(t.endswith("Type or paste additional items in the text box below each list, then click Add.")
                            for t in self.texts()))

    def test_close_is_at_the_bottom_right(self):
        self.returning()
        a = self.app()
        for show in (a.show_home, a.show_companies, a.show_help, a.show_about):
            show()
            self.root.update_idletasks()
            close = self.button("Close")
            bar = close.master
            self.assertEqual(close.pack_info()["side"], "right")
            right = [w for w in bar.pack_slaves() if w.pack_info()["side"] == "right"]
            self.assertIs(right[0], close, "Close is the right-most button")
            self.assertEqual(int(bar.grid_info()["row"]), 1, "in the bar along the bottom")

    def test_titles_show_a_short_set_and_show_all(self):
        a = self.app()
        a.go(1)
        titles = a._titles_chips
        self.assertGreater(len(titles.items), 10)
        self.assertEqual(len(titles.flow.items), 10)
        self.assertTrue(titles.more.cget("text").startswith("Show all"))
        titles._toggle_all()
        self.assertEqual(len(titles.flow.items), len(titles.items))

    def test_weighting_is_closed_and_pay_is_checked(self):
        a = self.app()
        a.go(1)
        fold = next(w for w in self.widgets(g.Fold))
        self.assertEqual(fold.title, "Adjust level and skill weighting")
        self.assertFalse(fold.opened)
        self.assertTrue(any("0 means ignore pay" in t for t in self.texts()))
        a.salary.set("abc")
        a.next()
        self.assertEqual(a.current, 1, "a bad number keeps you on the step")
        a.salary.set("85,000")
        a.next()
        self.assertEqual(a.value("min_salary_usd"), 85000)

    def test_select_all_and_deselect_all_and_titles_are_the_search_words(self):
        a = self.app()
        a.go(1)
        skills = next(c for c in self.widgets(g.ChipList) if any(w.cget("text") == "Key skills" for w in self.widgets(g.ttk.Label, c)))
        skills.set_all(False)
        self.assertEqual(skills.values(), [])
        self.assertTrue(skills.off_values(), "deselected chips stay, grey, so they can come back")
        skills.set_all(True)
        self.assertFalse(skills.off_values())
        for c in self.widgets(g.ChipList):
            texts = [b.cget("text") for b in self.widgets(g.ttk.Button, c)]
            self.assertIn("Select all", texts)
            self.assertIn("Deselect all", texts)
        a._titles_chips.add_text("Lab Manager")
        a.go(0)
        self.assertEqual(list(a.value("workday_search_terms")), list(a.value("target_titles")),
                         "big employers' sites are searched with the job titles")

    def test_scheduling_on_chosen_days(self):
        a = self.app()
        a.go(2)
        a.fav_picker.vars["Canada"].set(True)
        a.go(3)
        self.assertEqual([v.get() for v in a.day_vars], [True] * 7)
        a.repeat_var.set(True)
        for d in (1, 3, 5, 6):
            a.day_vars[d].set(False)
        self.button("Finish without checking").invoke()
        self.assertIn(("schedule", "04:00 0,2,4"), self.checks)
        self.assertEqual(self.saved()["setup_schedule"], {"days": [0, 2, 4], "time": "04:00"})

    def test_scheduling_needs_a_day(self):
        a = self.app()
        a.go(2)
        a.fav_picker.vars["Canada"].set(True)
        a.go(3)
        a.repeat_var.set(True)
        for v in a.day_vars:
            v.set(False)
        self.button("Finish without checking").invoke()
        self.assertFalse(self.profile.exists())

    # ---- job profiles -----------------------------------------------------------------
    def test_add_a_job_profile_with_its_own_job_list(self):
        self.returning()
        a = self.app()
        with mock.patch("tkinter.simpledialog.askstring", return_value="Admin jobs"):
            self.button("Add a job profile").invoke()
        self.assertEqual(a.screen, "setup")
        self.assertNotIn("Keep my current settings", self.texts(), "a new job profile starts fresh")
        new = self.tmp / "profiles" / "Admin jobs" / "profile.yaml"
        self.assertEqual(a.profile_path, new)
        a.go(2)
        a.fav_picker.vars["Canada"].set(True)
        a.go(3)
        self.button("Finish without checking").invoke()
        prof = yaml.safe_load(new.read_text(encoding="utf-8"))
        self.assertEqual(prof["setup_profile_name"], "Admin jobs")
        self.assertEqual(prof["files"]["output_file"], "jobs - Admin jobs.xlsx")
        self.assertEqual(Path(prof["files"]["sites_file"]).resolve(), (self.tmp / "sites.xlsx").resolve(), "one shared Company List")
        self.assertEqual(self.saved()["countries_favored"], ["Portugal"], "the first profile is untouched")
        self.assertEqual(a.screen, "home")
        self.assertEqual(a.profile_var.get(), "Admin jobs")
        a.switch_profile(self.profile)
        self.assertEqual(a.profile_var.get(), "My jobs")

    def test_a_new_job_profile_changes_role_without_a_warning(self):
        self.returning()
        a = self.app()
        with mock.patch("tkinter.simpledialog.askstring", return_value="Second"):
            a.add_profile()
        a.go(1)  # look at Job Match, change nothing
        a.go(0)
        a.family_list.selection_clear(0, "end")
        a.family_list.selection_set(1)
        a._pick_family()
        a.role_list.selection_set(0)
        a._pick_role()
        with mock.patch.object(g.messagebox, "askyesno", side_effect=AssertionError("warned")):
            a.next()
        self.assertEqual(a.current, 1)

    def test_a_first_launch_warns_only_after_role_settings_change(self):
        a = self.app()
        a.go(2)
        a.fav_picker.vars["Canada"].set(True)  # countries don't count: a new role keeps them
        a.go(0)
        a.family_list.selection_clear(0, "end")
        a.family_list.selection_set(1)
        a._pick_family()
        a.role_list.selection_set(0)
        a._pick_role()
        with mock.patch.object(g.messagebox, "askyesno", side_effect=AssertionError("warned")):
            a.next()
        a.go(1)
        a._titles_chips.add_text("Something Else Entirely")
        a.go(0)
        a.family_list.selection_clear(0, "end")
        a.family_list.selection_set(2)
        a._pick_family()
        a.role_list.selection_set(0)
        a._pick_role()
        with mock.patch.object(g.messagebox, "askyesno", return_value=True) as ask:
            a.next()
        self.assertTrue(ask.called, "a changed title list is worth a warning")

    def test_adding_a_job_profile_can_be_cancelled(self):
        self.returning()
        a = self.app()
        with mock.patch("tkinter.simpledialog.askstring", return_value="Temp"):
            a.add_profile()
        a.close()
        self.assertEqual(a.screen, "home")
        self.assertEqual(a.profile_path, self.profile)
        self.assertFalse((self.tmp / "profiles" / "Temp").exists(), "the empty folder is removed")

    def test_job_profile_names_must_be_new(self):
        self.returning()
        import profiles
        self.assertIsNotNone(profiles.check_name("my jobs", self.tmp))
        self.assertIsNotNone(profiles.check_name("  ", self.tmp))
        self.assertIsNone(profiles.check_name("Data analyst", self.tmp))

    # ---- a returning user ----------------------------------------------------------
    def returning(self, role="data-analytics-bi--data-analyst"):
        prof = sw.new_profile(g.role_file(g.catalog(), role))
        sw.put(prof, ("countries_favored",), sw.as_seq(["Portugal"]))
        sw.put(prof, ("min_salary_usd",), 90000)
        sw.put(prof, (g.ROLE_KEY,), role)
        sw.save(prof, self.profile)

    def test_returning_user_opens_the_daily_home_and_keeps_the_saved_role(self):
        self.returning()
        a = self.app()
        self.assertEqual(a.screen, "home")
        self.button("Change what I look for").invoke()
        self.assertEqual(a.screen, "setup")
        self.assertIn("Keep my current settings", self.texts())
        self.assertEqual(a.role_choice.get(), "keep")
        fam = a.family_list.get(a.family_list.curselection()[0])
        role = a.role_list.get(a.role_list.curselection()[0])
        self.assertEqual((fam, role), ("Data analytics and business intelligence", "Data analyst"))
        self.assertFalse(a.unsaved())
        a.leave_setup()
        self.assertEqual(a.screen, "home")

    def test_the_x_on_a_return_visit_goes_back_to_home(self):
        self.returning()
        a = self.app()
        self.button("Change what I look for").invoke()
        a.close()
        self.assertEqual(a.screen, "home", "the window stays open, on Home")
        self.assertTrue(self.root.winfo_exists())

    def test_the_x_on_a_first_launch_closes_the_window(self):
        a = self.app()
        with mock.patch.object(g.messagebox, "askyesnocancel", return_value=False):
            a.close()
        self.assertFalse(self.profile.exists(), "nothing saved when the person says no")
        with self.assertRaises(tk.TclError):
            self.root.winfo_exists()

    def test_changing_role_replaces_role_settings_and_keeps_countries_and_pay(self):
        self.returning()
        a = self.app(start="setup")
        it = next(i for i, (name, _) in enumerate(a.families) if name == "Finance and accounting")
        a.family_list.selection_clear(0, "end")
        a.family_list.selection_set(it)
        a._pick_family()
        a.role_list.selection_set(0)
        a._pick_role()
        with mock.patch.object(g.messagebox, "askyesno", return_value=True) as ask:
            a.next()
        self.assertIn("Countries and pay stay.", ask.call_args[0][1])
        a.go(3)
        self.button("Finish without checking").invoke()
        prof = self.saved()
        self.assertTrue(prof["setup_role"].startswith("finance-accounting--"))
        self.assertNotIn("Data Analyst", prof["target_titles"])
        self.assertEqual(prof["countries_favored"], ["Portugal"])
        self.assertEqual(prof["min_salary_usd"], 90000)
        self.assertTrue(list((self.tmp / "backups").glob("profile*")), "the old settings were backed up")

    def test_update_the_scores_question(self):
        self.returning()
        (self.tmp / "jobhunt.db").write_bytes(b"")
        a = self.app(start="setup")
        a.go(1)
        a._titles_chips.add_text("Report Writer")
        a.go(3)
        seen = {}
        with mock.patch.object(g.SetupApp, "ask_rescore", autospec=True, side_effect=lambda app: seen.setdefault("asked", True)), \
             mock.patch.object(g, "CommandWindow") as cw:
            self.button("Finish without checking").invoke()
        self.assertTrue(seen.get("asked"))
        self.assertEqual(cw.call_args[0][2][-1], "rescore", "Yes updates the scores now")

    def test_update_the_scores_dialog_wording(self):
        self.returning()
        a = self.app()
        def look():
            win = a.rescore_dialog
            texts = [w.cget("text") for w in self.widgets((g.ttk.Button, g.ttk.Label), win)]
            self.assertIn("Yes, update the scores in my existing results", texts)
            self.assertIn("No: Update the scores during my next check", texts)
            self.assertTrue(any("reflected in the Score column" in t for t in texts))
            next(b for b in self.widgets(g.ttk.Button, win) if b.cget("text").startswith("No:")).invoke()
        self.root.after(200, look)
        self.assertFalse(a.ask_rescore(), "No leaves the scores for the next check")

    def test_check_companies_now_does_not_ask(self):
        self.returning()
        (self.tmp / "jobhunt.db").write_bytes(b"")
        a = self.app(start="setup")
        a.go(1)
        a._titles_chips.add_text("Report Writer")
        a.go(3)
        with mock.patch.object(g.SetupApp, "ask_rescore", side_effect=AssertionError("asked")):
            self.button("Check companies now").invoke()
        self.assertEqual(self.checks[-1][0], "first")

    def test_saying_no_to_a_new_role_keeps_everything(self):
        self.returning()
        a = self.app(start="setup")
        a.family_list.selection_clear(0, "end")
        a.family_list.selection_set(0)
        a._pick_family()
        a.role_list.selection_set(0)
        a._pick_role()
        with mock.patch.object(g.messagebox, "askyesno", return_value=False):
            a.next()
        self.assertEqual(a.current, 0)
        self.assertIn("Data Analyst", a.value("target_titles"))

    def test_an_old_profile_without_a_saved_role_finds_it_by_titles(self):
        prof = sw.new_profile(g.role_file(g.catalog(), "software-development--software-engineer"))
        sw.save(prof, self.profile)
        a = self.app(start="setup")
        self.assertEqual(a.applied_preset.stem, "software-development--software-engineer")

    def test_unknown_countries_are_dropped_on_save(self):
        self.returning()
        prof = sw.load(self.profile)
        sw.put(prof, ("countries_favored",), sw.as_seq(["uk", "Narnia"]))
        sw.save(prof, self.profile)
        a = self.app(start="setup")
        a.go(3)
        self.button("Finish without checking").invoke()
        self.assertEqual(self.saved()["countries_favored"], ["United Kingdom"])

    # ---- the daily home -----------------------------------------------------------------
    def test_daily_home_shows_the_last_check_counts_and_best_jobs(self):
        self.returning()
        self.finished_check([("Strong", 91, "New", "Data Analyst", "Northwind", "https://x.example/1"),
                             ("Possible", 60, "New", "Reporting Analyst", "Contoso", "https://x.example/2"),
                             ("Low", 40, "Applied", "Clerk", "Fabrikam", "https://x.example/3")])
        a = self.app()
        texts = self.texts()
        self.assertTrue(any(t.startswith("Last check finished ") for t in texts), texts)
        self.assertIn("Jobs marked New", texts)
        self.assertIn("2", texts, "two rows are marked New")
        self.assertIn("Strong matches", texts)
        self.assertIn("*Be sure to check your Company List and update if necessary.", texts)
        self.assertTrue(any(t.startswith("Showing 2 jobs marked New. Open the job list for all jobs.") for t in texts))
        self.assertIn("Close", texts)
        rows = [a.home_table.item(i)["values"] for i in a.home_table.get_children()]
        self.assertEqual([r[0] for r in rows], ["Strong", "Possible"])
        self.assertEqual(rows[0][1:], ["Data Analyst", "Northwind", "New"])
        self.assertEqual(self.button("Open job list").cget("style"), "Primary.TButton")
        self.button("Check again").invoke()
        self.assertIn(("today", "data-analytics-bi"), self.checks)

    def test_a_running_check_says_so_and_shows_no_count(self):
        import summary
        self.returning()
        self.finished_check([("Strong", 91, "New", "Data Analyst", "Northwind", "")])
        summary.start_run(self.tmp, "today")
        self.app()
        texts = self.texts()
        self.assertIn("A check is running", texts)
        self.assertNotIn("Jobs marked New", texts)
        self.assertIn("disabled", self.button("Check again").state())

    def test_an_old_check_gets_a_banner(self):
        import json
        self.returning()
        self.finished_check([])
        lr = json.loads((self.tmp / "last_run.json").read_text(encoding="utf-8"))
        lr["finished"] = "2026-01-02T07:42:00"
        (self.tmp / "last_run.json").write_text(json.dumps(lr), encoding="utf-8")
        self.app()
        self.assertTrue(any(t.startswith("The last check was ") and t.endswith("days ago") for t in self.texts()))
        self.assertIn("Last check finished Friday, January 2, 2026, 7:42 AM. Open the job list, use View job, then set your status.",
                      self.texts())

    # ---- company list, help, about ---------------------------------------------------------
    def test_company_list_keeps_the_site_tools(self):
        self.returning()
        a = self.app()
        a.show_companies()
        self.assertIn("Company List", self.texts())
        self.assertIn("Home", self.texts())
        for text in ("Open in Excel", "Check the list", "Check and add", "Check everything now", "Balance the week",
                     "Switch on companies for Data analytics and business intelligence", "Start over with a new list..."):
            self.button(text)
        self.assertTrue((self.tmp / "sites.xlsx").exists())
        self.button("Check everything now").invoke()
        self.assertIn(("all", "data-analytics-bi"), self.checks)

    def test_start_the_company_list_over(self):
        self.returning()
        a = self.app()
        a.show_companies()
        a._start_sites_over(self.tmp / "sites.xlsx")
        self.assertTrue((self.tmp / "sites.xlsx").exists())
        self.assertTrue(list((self.tmp / "backups").glob("sites*")))

    def test_about_has_the_career_data_credit_and_help_has_the_license(self):
        self.returning()
        a = self.app()
        a.show_about()
        self.assertTrue(any("O*NET" in t for t in self.texts()))
        a.show_help()
        self.assertTrue(any("GNU General Public License" in t for t in self.texts()))
        self.assertTrue(any(str(self.tmp) in t for t in self.texts()), "the folder is shown in Help")

    def test_main_screens_avoid_the_old_words(self):
        """The words the UX spec retires are not on the main screens (the weighting section may keep them)."""
        self.returning()
        self.finished_check([("Strong", 91, "New", "Data Analyst", "Northwind", "")])
        a = self.app()
        screens = [("home", lambda: a.show_home()), ("companies", a.show_companies), ("help", a.show_help)]
        screens += [(f"step {n}", lambda n=n: a.show_setup(n)) for n in range(4)]
        for name, show in screens:
            show()
            self.root.update_idletasks()
            folds = [f.body for f in self.widgets(g.Fold) if f.title == "Adjust level and skill weighting"]
            inside = {w for f in folds for w in self.widgets((tk.Label, g.ttk.Label, g.ttk.Button), f)}
            for w in self.widgets((tk.Label, g.ttk.Label, g.ttk.Button, g.ttk.Checkbutton, g.ttk.Radiobutton)):
                if w in inside:
                    continue
                text = str(w.cget("text")).lower()
                for word in self.BANNED:
                    self.assertNotRegex(text, rf"\b{word}\b", f"{name}: {text!r}")

    def test_window_shows_the_badge(self):
        a = self.app()
        if sys.platform != "win32":  # Windows takes the .ico file and keeps no image to look at
            self.assertEqual((a._icon.width(), a._icon.height()), (256, 256))

    def test_sidebar_shows_the_logo(self):
        a = self.app()
        self.assertIsNotNone(a.logo, "the wordmark loads")
        labels = [w for w in self.widgets(tk.Label) if w.cget("image")]
        self.assertTrue(labels)
        self.assertNotIn("Open that folder", self.texts())


@unittest.skipUnless(g, "Python has no Tk here")
class NoWindow(unittest.TestCase):
    def test_finished_text(self):
        self.assertEqual(g.finished_text("2026-12-26T07:42:00"), "Saturday, December 26, 2026, 7:42 AM")
        self.assertEqual(g.finished_text("2026-12-26T19:05:00"), "Saturday, December 26, 2026, 7:05 PM")

    def test_saved_role_and_family(self):
        cat = g.catalog()
        f = g.role_file(cat, "laboratory--genetics-genomics-lab")
        self.assertEqual(g.family_of(cat, f), ("laboratory", "Laboratory"))
        self.assertEqual(g.saved_role({"setup_role": "laboratory--genetics-genomics-lab"}, cat), f)
        self.assertIsNone(g.saved_role({"target_titles": ["Juggler"]}, cat))
        self.assertEqual(g.family_of(cat, Path(cat["custom"]["file"])), (None, None))
