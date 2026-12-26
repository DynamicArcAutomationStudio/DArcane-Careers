import json, os, sys, tempfile, unittest
from datetime import datetime
from pathlib import Path
_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(_HERE, "..", "app"), os.path.join(_HERE, "..")):      # DArcane keeps the engine in app/, master next to tests/
    if os.path.isdir(_p):
        sys.path.insert(0, _p)
from openpyxl import Workbook, load_workbook
import batching, presetlib, summary, xlsxio
from store import Store

JOB = {"title": "IT Operations Manager", "location": "Austin, TX, United States", "remote": None, "url": "https://x.example/1",
       "department": "", "posted": "", "salary": "", "description": "ITIL ServiceNow", "has_detail": True}


def make_sites(path, rows, heads=("Enabled", "Company", "URL", "Type", "Notes", "Group", "Day", "Families")):
    wb = Workbook()
    ws = wb.active
    ws.title = "Sites"
    ws.append(list(heads))
    for r in rows:
        ws.append(r)
    wb.save(path)


class StatusAndMatchTests(unittest.TestCase):
    def test_status_list_and_legacy(self):
        self.assertEqual(xlsxio.STATUSES, ["New", "Interested", "Applied", "Interviewing", "Offer", "Not applying", "Closed"])
        for old, new in [("Phone Screen", "Interviewing"), ("interview", "Interviewing"), ("Rejected", "Closed"),
                         ("Withdrawn", "Closed"), ("Not a fit", "Not applying"), ("applied", "Applied"), ("", "New"), (None, "New"),
                         ("My own word", "My own word")]:
            self.assertEqual(xlsxio.normalize_status(old), new, old)

    def test_match_label(self):
        detail = "title 0.90 | keywords 0.70 | seniority 1.00 | location 1.00"
        self.assertEqual(xlsxio.match_label(88, detail), "Strong")
        self.assertEqual(xlsxio.match_label(88, "title 0.40 | keywords 0.90"), "Possible")      # high score but the title did not really match
        self.assertEqual(xlsxio.match_label(88, "title 0.90 | keywords 0.20"), "Possible")      # few skills matched
        self.assertEqual(xlsxio.match_label(60, detail), "Possible")
        self.assertEqual(xlsxio.match_label(40, detail), "Low")
        self.assertEqual(xlsxio.match_label(85), "Strong")                                       # no breakdown: score decides
        self.assertEqual(xlsxio.match_label(None), "")
        self.assertEqual(xlsxio.match_label(70, detail, {"match_strong_score": 65}), "Strong")

    def test_columns(self):
        heads = [h for h, _, _ in xlsxio.JOB_COLS]
        self.assertEqual(heads[:3], ["Match", "Score", "Status"])
        self.assertIn("View job", heads)
        self.assertNotIn("Link", heads)


class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.store = Store(self.d / "t.db")
        self.store.upsert_job("j1", "https://s", "greenhouse", "Acme", JOB)
        self.store.upsert_job("j2", "https://s", "greenhouse", "Beta", dict(JOB, title="Service Desk Manager", url="https://x.example/2"))
        self.store.set_score("j1", 90.0, "title 1.00 | keywords 0.80 | seniority 1.00", "")
        self.store.set_score("j2", 60.0, "title 0.80 | keywords 0.30", "")
        self.store.db.commit()

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_legacy_status_migrates_and_match_written(self):
        self.store.db.execute("UPDATE jobs SET status='Phone Screen' WHERE id='j2'")
        self.store.db.commit()
        path, n = xlsxio.write_tracker(self.d / "jobs.xlsx", self.store, [], 35, 0)
        ws = load_workbook(path)["Jobs"]
        head = [c.value for c in ws[1]]
        rows = {r[head.index("Company")]: r for r in ws.iter_rows(min_row=2, values_only=True)}
        self.assertEqual(rows["Acme"][head.index("Match")], "Strong")
        self.assertEqual(rows["Beta"][head.index("Match")], "Possible")
        self.assertEqual(rows["Beta"][head.index("Status")], "Interviewing")
        self.assertTrue(rows["Acme"][head.index("View job")].startswith("https://"))
        self.assertEqual(ws["B1"].comment.text, "Strong means the title matched and several skills matched.")

    def test_old_workbook_status_words_are_understood(self):
        path, _ = xlsxio.write_tracker(self.d / "jobs.xlsx", self.store, [], 35, 0)
        wb = load_workbook(path)
        ws = wb["Jobs"]
        head = [c.value for c in ws[1]]
        for row in ws.iter_rows(min_row=2):
            if row[head.index("Company")].value == "Acme":
                row[head.index("Status")].value = "Not a fit"
        wb.save(path)
        xlsxio.import_tracking(path, self.store)
        self.assertEqual(self.store.tracking("j1")["status"], "Not applying")

    def test_daily_summary(self):
        root = self.d
        path, _ = xlsxio.write_tracker(root / "jobs.xlsx", self.store, [], 35, 0)
        summary.start_run(root, "all")
        s = summary.daily_summary(path, root)
        self.assertTrue(s["running"])
        summary.finish_run(root, sites_checked=40, sites_skipped=3, new_jobs=2, tracker=str(path))
        s = summary.daily_summary(path, root, now=datetime.now())
        self.assertFalse(s["running"])
        self.assertEqual((s["new_count"], s["strong_count"], s["from_last_check"], s["sites_skipped"], s["days_ago"]), (2, 1, 2, 3, 0))
        self.assertEqual([r["match"] for r in s["rows"]], ["Strong", "Possible"])
        self.assertEqual(s["rows"][0]["company"], "Acme")
        self.assertTrue(s["rows"][0]["url"].startswith("https://"))
        # marking a job Applied removes it from the New counts
        wb = load_workbook(path)
        ws = wb["Jobs"]
        head = [c.value for c in ws[1]]
        for row in ws.iter_rows(min_row=2):
            if row[head.index("Company")].value == "Acme":
                row[head.index("Status")].value = "Applied"
        wb.save(path)
        s = summary.daily_summary(path, root)
        self.assertEqual((s["new_count"], s["strong_count"]), (1, 0))

    def test_no_files_yet(self):
        s = summary.daily_summary(self.d / "nothing.xlsx", self.d / "empty")
        self.assertIsNone(s["last_finished"])
        self.assertFalse(s["has_jobs_file"])
        self.assertEqual(s["rows"], [])

    def test_failed_and_interrupted(self):
        summary.finish_run(self.d, new_jobs=5)
        summary.start_run(self.d)
        summary.fail_run(self.d, "boom")
        s = summary.daily_summary(self.d / "x.xlsx", self.d)
        self.assertTrue(s["failed"])
        self.assertEqual(s["from_last_check"], 5)           # the earlier finished check is still reported
        lr = json.loads((self.d / "last_run.json").read_text())
        lr.update(state="running", started="2020-01-01T00:00:00")
        (self.d / "last_run.json").write_text(json.dumps(lr))
        self.assertTrue(summary.daily_summary(self.d / "x.xlsx", self.d)["interrupted"])


class BatchingTests(unittest.TestCase):
    def sites(self, n_wd=21, n_other=40):
        rows = [{"url": f"https://c{i}.wd5.myworkdayjobs.com/en/ext", "type": "Auto"} for i in range(n_wd)]
        rows += [{"url": f"https://jobs.example{i % 9}.com/p{i}", "type": "greenhouse"} for i in range(n_other)]
        return rows

    def test_even_and_workday_dealt_out(self):
        s = self.sites()
        d = batching.balance(s)
        per = [d.count(x) for x in range(7)]
        self.assertLessEqual(max(per) - min(per), 1)
        wd = [d[i] for i, x in enumerate(s) if batching.is_workday(x)]
        self.assertEqual({wd.count(x) for x in range(7)}, {3})            # 21 Workday sites -> exactly 3 per day
        self.assertEqual(batching.balance(s), d)                          # deterministic

    def test_same_host_spread(self):
        s = [{"url": f"https://jobs.same.com/team{i}", "type": "Auto"} for i in range(7)]
        self.assertEqual(sorted(batching.balance(s)), list(range(7)))

    def test_balance_rows(self):
        rows = [{"URL": f"https://a{i}.com", "Type": "Auto"} for i in range(14)]
        batching.balance_rows(rows)
        self.assertEqual({r["Day"] for r in rows}, set(batching.DAYS))

    def test_auto_balance_file(self):
        p = Path(tempfile.mkdtemp()) / "sites.xlsx"
        rows = [["Y", f"Co{i}", f"https://c{i}.wd1.myworkdayjobs.com/x", "Auto", "", "G", "Daily", ""] for i in range(14)]
        rows.append(["N", "Off", "https://off.example.com", "Auto", "", "G", "Mon", ""])
        make_sites(p, rows)
        res = batching.auto_balance_days(p)
        self.assertEqual(res["sites"], 14)
        self.assertTrue(Path(res["backup"]).exists())
        sites = xlsxio.read_sites(p, include_disabled=True)
        days = {s["company"]: s["day"] for s in sites}
        self.assertEqual(days["Off"], "Mon")                               # a switched-off row keeps its Day
        self.assertEqual({days[f"Co{i}"] for i in range(14)}, set(batching.DAYS))
        self.assertEqual([res["workday_per_day"][d] for d in batching.DAYS], [2] * 7)

    def test_missing_day_column_is_added(self):
        p = Path(tempfile.mkdtemp()) / "sites.xlsx"
        make_sites(p, [["Y", "A", "https://a.example.com", "Auto", ""], ["Y", "B", "https://b.example.com", "Auto", ""]],
                   heads=("Enabled", "Company", "URL", "Type", "Notes"))
        batching.auto_balance_days(p)
        self.assertEqual(sorted(s["day"] for s in xlsxio.read_sites(p)), ["Mon", "Tue"])

    def test_families_column_read_and_apply(self):
        p = Path(tempfile.mkdtemp()) / "sites.xlsx"
        make_sites(p, [["Y", "Gen", "https://gen.example.com", "Auto", "", "", "", ""],
                       ["Y", "Fin", "https://fin.example.com", "Auto", "", "", "", "Finance and accounting"],
                       ["Y", "Both", "https://both.example.com", "Auto", "", "", "", "finance-and-accounting, human-resources"],
                       ["Y", "HR", "https://hr.example.com", "Auto", "", "", "", "Human resources"]])
        self.assertEqual({s["company"]: s["families"] for s in xlsxio.read_sites(p)}["Fin"], "Finance and accounting")
        res = batching.apply_family(p, "Finance and accounting", pause_others=True)
        self.assertEqual((res["enabled"], res["paused"], res["general"]), (2, 1, 1))
        on = {s["company"] for s in xlsxio.read_sites(p)}
        self.assertEqual(on, {"Gen", "Fin", "Both"})
        res = batching.apply_family(p, "Human resources")                  # default: nothing is paused, tagged rows come on
        self.assertEqual((res["enabled"], res["paused"]), (2, 0))
        self.assertEqual({s["company"] for s in xlsxio.read_sites(p)}, {"Gen", "Fin", "Both", "HR"})
        self.assertEqual(batching.apply_family(p, "")["enabled"], 0)       # custom / no family: nothing changes

    def test_first_check_selection(self):
        sites = [{"company": "T", "families": "finance-and-accounting", "day": "Wed"},
                 {"company": "Other", "families": "human-resources", "day": "Mon"},
                 {"company": "GenToday", "families": "", "day": "Mon"},
                 {"company": "GenLater", "families": "", "day": "Tue"}]
        got, ntag, ngen = batching.pick_family_sites(sites, "Finance and accounting", 0)
        self.assertEqual([s["company"] for s in got], ["T", "GenToday"])
        got, ntag, ngen = batching.pick_family_sites(sites, "Legal professionals", 0)           # nothing tagged: today's batch
        self.assertEqual((ntag, sorted(s["company"] for s in got)), (0, ["GenToday", "Other"]))


class BulkAndPresetTests(unittest.TestCase):
    def test_add_items(self):
        new, added, skipped = presetlib.add_items(["Data Analyst"], "data analyst, SQL\n\n  Tableau ; sql\n\u2022 Power BI\n")
        self.assertEqual(new, ["Data Analyst", "SQL", "Tableau", "Power BI"])
        self.assertEqual((added, skipped), (3, 2))

    def test_values_merge_default_exclusions(self):
        d = Path(tempfile.mkdtemp())
        (d / "_custom.json").write_text(json.dumps({"family": "Custom", "values": {"avoid_title_terms": ["intern", "Trainee"]}}))
        (d / "a.json").write_text(json.dumps({"schema": 1, "family": "F", "family_id": "f", "role": "R", "role_id": "r", "description": "d",
                                               "examples": ["x"], "values": {"target_titles": ["T"], "title_keywords": ["t"],
                                                                             "avoid_title_terms": ["sales", "INTERN"]}}))
        v = presetlib.values_for(d / "a.json")
        self.assertEqual(v["avoid_title_terms"], ["sales", "INTERN", "Trainee"])
        self.assertEqual(v["keywords_must"], [])                       # not mentioned by the role -> cleared
        self.assertIs(v["allow_audit_titles"], False)
        self.assertNotIn("countries_favored", v)
        self.assertNotIn("min_salary_usd", v)
        cat = presetlib.load_catalog(d)
        self.assertEqual(cat["families"][0]["roles"][0]["name"], "R")
        self.assertEqual(cat["custom"]["id"], "custom")
        self.assertEqual(presetlib.blank_values(d)["avoid_title_terms"], ["intern", "Trainee"])
        self.assertEqual(presetlib.blank_values(d)["target_titles"], [])


if __name__ == "__main__":
    unittest.main()


def _presets_dir():
    for p in (os.path.join(_HERE, "..", "app", "profiles", "presets"), os.path.join(_HERE, "..", "presets")):
        if os.path.isdir(p) and any(f.endswith(".json") for f in os.listdir(p)):
            return Path(p)
    return None


class RemoteDetectionTests(unittest.TestCase):
    def setUp(self):
        import scoring
        self.s = scoring.Scorer({"countries_favored": ["Canada"], "accept_remote": True, "remote_bonus": 8,
                                 "target_titles": ["Engineering Manager"]}, None)

    def test_distributed_in_title_is_not_remote(self):
        _, _, remote = self.s.location_score({"title": "Engineering Manager - Distributed Systems", "location": "Toronto, Canada"})
        self.assertFalse(remote)

    def test_real_remote_words_still_count(self):
        for loc, title in [("Remote - Canada", "Engineering Manager"), ("Toronto", "Engineering Manager (Remote)"),
                           ("Distributed - Americas", "Engineering Manager")]:
            _, _, remote = self.s.location_score({"title": title, "location": loc})
            self.assertTrue(remote, (loc, title))
        _, _, remote = self.s.location_score({"title": "Engineering Manager", "location": "Berlin", "remote": 1})
        self.assertTrue(remote)


class WorkdayHostTests(unittest.TestCase):
    def test_only_the_host_counts(self):
        yes = ["https://acme.wd5.myworkdayjobs.com/en-US/Careers", "https://myworkdayjobs.com/x", "POST https://a.myworkdaysite.com/recruiting/b",
               "acme.wd1.myworkdayjobs.com/Careers", "https://acme.wd1.myworkdayjobs.com:443/x"]
        no = ["https://example.com/jobs?ref=myworkdayjobs.com", "https://myworkdayjobs.com.evil.example/jobs",
              "https://notmyworkdayjobs.com/x", "https://myworkdayjobs.com@evil.example/x", "https://example.com/myworkdaysite.com", ""]
        for u in yes:
            self.assertTrue(batching.is_workday({"url": u}), u)
        for u in no:
            self.assertFalse(batching.is_workday({"url": u}), u)
        self.assertTrue(batching.is_workday({"url": "https://example.com", "type": "Workday"}))


class FamilyIdTests(unittest.TestCase):
    def test_name_and_id_are_the_same_family(self):
        for name, fid in [("Finance and accounting", "finance-accounting"), ("Risk, compliance, and audit", "risk-compliance-audit"),
                          ("Data analytics and business intelligence", "data-analytics-bi"),
                          ("Cybersecurity and information security", "cybersecurity"), ("IT infrastructure and operations", "it-infrastructure-operations")]:
            self.assertEqual(batching.family_slug(name), fid)
            self.assertEqual(batching.family_slug(fid), fid)

    def test_starter_tags_are_known_families(self):
        import csv
        d = _presets_dir()
        f = next((os.path.join(b, "sites.csv") for b in (os.path.join(_HERE, "..", "app", "starter"), os.path.join(_HERE, "..", "starter"))
                  if os.path.exists(os.path.join(b, "sites.csv"))), None)
        if not (d and f):
            self.skipTest("no starter list or presets in this tree")
        ids = {n.split("--")[0] for n in os.listdir(d) if "--" in n}
        rows = list(csv.DictReader(open(f, encoding="utf-8-sig")))
        for r in rows:
            for fam in batching.parse_families(r.get("Families")):
                self.assertIn(fam, ids, r["Company"])
        self.assertTrue(all(r.get("Day") for r in rows))


@unittest.skipUnless(_presets_dir(), "no JSON presets in this tree")
class PresetFileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = _presets_dir()
        cls.files = sorted(f for f in cls.dir.glob("*.json") if f.name != presetlib.CUSTOM_FILE)

    def test_every_preset_is_valid(self):
        self.assertGreaterEqual(len(self.files), 60)
        seen = set()
        for f in self.files:
            d = presetlib.read_preset(f)
            self.assertEqual(presetlib.problems(d), [], f.name)
            self.assertEqual(f.name, f"{d['family_id']}--{d['role_id']}.json")
            self.assertNotIn((d["family_id"], d["role_id"]), seen)
            seen.add((d["family_id"], d["role_id"]))
            for k in ("target_titles", "title_keywords"):
                v = d["values"][k]
                self.assertEqual(len(v), len({x.lower() for x in v}), f"{f.name} {k} has duplicates")
            self.assertTrue(set(d["values"]) <= set(presetlib.REPLACED_KEYS), f.name)
            self.assertTrue(d["description"].endswith("."), f.name)

    def test_eighteen_launch_families_present(self):
        fams = {presetlib.read_preset(f)["family_id"] for f in self.files}
        want = {"it-infrastructure-operations", "cybersecurity", "project-program-management", "finance-accounting", "risk-compliance-audit",
                "human-resources", "business-operations", "software-development", "data-analytics-bi", "engineering", "supply-chain-logistics",
                "procurement-sourcing", "healthcare-administration", "manufacturing-management", "marketing-communications",
                "sales-account-management", "legal-professionals", "education-administration"}
        self.assertTrue(want <= fams, want - fams)

    def test_new_roles_have_ten_titles_and_own_titles_score_in(self):
        import scoring
        for f in self.files:
            d = presetlib.read_preset(f)
            vals = presetlib.values_for(f, self.dir)
            sc = scoring.Scorer(dict(vals), None)
            if d["family_id"] != "administrative-support" and "ten" not in d.get("note", "") and d["role_id"] in (
                    "systems-administration", "network-engineering", "accounting-controllership", "internal-audit", "student-services-enrollment"):
                self.assertEqual(len(vals["target_titles"]), 10, f.name)
            for t in vals["target_titles"]:
                self.assertGreaterEqual(sc.title_score(t), 0.99, f"{f.name}: {t} is hidden by this role's own exclusion words")
                self.assertGreaterEqual(sc.title_score("Senior " + t), 0.99, f"{f.name}: Senior {t}")

    def test_catalog_and_custom(self):
        cat = presetlib.load_catalog(self.dir)
        self.assertGreaterEqual(len(cat["families"]), 18)
        self.assertIsNotNone(cat["custom"])
        blank = presetlib.blank_values(self.dir)
        self.assertEqual(blank["target_titles"], [])
        for w in ("intern", "internship", "trainee", "apprentice", "student", "unpaid", "volunteer"):
            self.assertIn(w, blank["avoid_title_terms"])

    def test_default_exclusions_merge_and_student_roles(self):
        import scoring
        v = presetlib.values_for(self.dir / "finance-accounting--accounting-controllership.json")
        self.assertIn("intern", [x.lower() for x in v["avoid_title_terms"]])
        sc = scoring.Scorer(dict(v), None)
        self.assertEqual(sc.title_score("Accounting Intern"), 0.0)
        v = presetlib.values_for(self.dir / "education-administration--student-services-enrollment.json")
        self.assertNotIn("student", [x.lower() for x in v["avoid_title_terms"]])
        self.assertIn("intern", [x.lower() for x in v["avoid_title_terms"]])

    def test_audit_roles_opt_in(self):
        import scoring
        v = presetlib.values_for(self.dir / "risk-compliance-audit--internal-audit.json")
        self.assertTrue(v["allow_audit_titles"])
        self.assertGreaterEqual(scoring.Scorer(dict(v), None).title_score("Senior Internal Auditor"), 0.99)
        v = presetlib.values_for(self.dir / "finance-accounting--accounting-controllership.json")
        self.assertEqual(scoring.Scorer(dict(v), None).title_score("Internal Auditor"), 0.0)       # default behaviour unchanged

    def test_unrelated_titles_do_not_match(self):
        import scoring
        unrelated = ["Registered Nurse", "Truck Driver", "Line Cook", "Barista", "Electrician Apprentice", "Warehouse Associate"]
        for f in self.files:
            sc = scoring.Scorer(dict(presetlib.values_for(f, self.dir)), None)
            for t in unrelated:
                self.assertLess(sc.title_score(t), 0.5, f"{f.name} matches {t}")
