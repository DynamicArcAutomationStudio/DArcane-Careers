import os, sys, tempfile, unittest
_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(_HERE, "..", "app"), os.path.join(_HERE, "..")):      # DArcane keeps the engine in app/, master next to tests/
    if os.path.isdir(_p):
        sys.path.insert(0, _p)
from geo import place_info
from xlsxio import degree_requirement, JOB_COLS


class StateTests(unittest.TestCase):
    def test_us_forms(self):
        for loc, st in [("Cedar Park, TX, United States", "Texas"), ("Houston, Texas, USA", "Texas"), ("US-TX-Austin", "Texas"),
                        ("US - California - San Diego", "California"), ("United States, Georgia, Fayetteville", "Georgia"),
                        ("New York, NY, US", "New York"), ("Washington, District of Columbia, United States", "District of Columbia"),
                        ("Sunnyvale, Californie, \u00c9tats-Unis d'Am\u00e9rique", "California")]:
            self.assertEqual(place_info(loc)["state"], st, loc)

    def test_other_countries(self):
        self.assertEqual(place_info("Toronto, CA-ON, CAN")["state"], "Ontario")
        self.assertEqual(place_info("Mississauga Ontario Canada")["city"], "Mississauga")
        self.assertEqual(place_info("Sydney, NSW, Australia")["state"], "New South Wales")
        self.assertEqual(place_info("BENGALURU, KARNATAKA, India")["state"], "Karnataka")
        self.assertEqual(place_info("Katowice, Silesian Voivodeship, PL")["state"], "Silesian Voivodeship")

    def test_none_and_multiple(self):
        self.assertEqual(place_info("Tokyo, Japan")["state"], "")
        self.assertEqual(place_info("Barcelona, Barcelona, Spain")["state"], "")
        self.assertEqual(place_info("Tbilisi, Georgia")["state"], "")          # the country, not the US state
        self.assertEqual(place_info("Boston, MA; Austin, TX, US")["state"], "Multiple")
        self.assertEqual(place_info("")["state"], "")


class DegreeTests(unittest.TestCase):
    def test_cases(self):
        for text, want in [
            ("Minimum Qualifications: Bachelor's degree or equivalent practical experience.", "Degree/Experience"),
            ("Bachelor's degree in IT or related field required.", "Required"),
            ("Bachelor's degree preferred or equivalent experience", "Preferred"),
            ("Bachelor's degree required (or equivalent) and MBA preferred", "Degree/Experience"),
            ("Bachelor's degree required. Master's preferred.", "Required"),
            ("Bachelor's degree in a related field preferred; 5 years experience required.", "Preferred"),
            ("Education: Bachelor's/University degree, Master's degree preferred", "Required"),
            ("A bachelor's degree is a plus.", "Preferred"),
            ("Degree recommended; suggested field: IT.", "Preferred"),
            ("What you bring: 5 years of ITIL. Nice to have: Master's degree in IT.", "Preferred"),
            ("Requirements: Bachelor's degree in Finance or Accounting.", "Required"),
            ("Must hold a Bachelor's degree in Computer Science.", "Required"),
            ("Preferred Qualifications: MBA. Minimum Qualifications: Bachelor's degree.", "Required"),
            ("Degree is not required for this role.", ""),
            ("No degree required, but a bachelor's degree is desirable.", "Preferred"),
            ("A high degree of passion; 360-degree feedback; master data owner; 400 associates.", ""),
            ("", ""), (None, "")]:
            self.assertEqual(degree_requirement(text), want, text)

    def test_columns(self):
        heads = [h for h, _, _ in JOB_COLS]
        self.assertEqual(heads[heads.index("Country") + 1], "State")
        self.assertIn("Degree", heads)


class PresetTests(unittest.TestCase):
    def _scorer(self, name):
        import presetlib
        from scoring import Scorer
        here = os.path.join(_HERE, "..", "app", "profiles", "presets", name + ".json")   # release 5: the JSON roles
        self.assertTrue(os.path.exists(here), f"{name}.json is missing")
        return Scorer(presetlib.values_for(here))

    def test_executive_admin(self):
        s = self._scorer("administrative-support--executive-admin")
        for t in ("Executive Assistant to the CEO", "Office Manager", "Senior Administrative Assistant"):
            self.assertGreaterEqual(s.title_score(t), 0.5, t)
        for t in ("Data Analyst", "Medical Assistant", "Software Engineer", "Data Entry Clerk"):
            self.assertEqual(s.title_score(t), 0, t)

    def test_data_analytics(self):
        s = self._scorer("data-analytics-bi--data-analyst")
        for t in ("Senior Data Analyst", "Business Intelligence Analyst II", "Reporting Analyst"):
            self.assertGreaterEqual(s.title_score(t), 0.5, t)
        for t in ("Executive Assistant", "Data Engineer", "Financial Analyst", "Data Center Technician"):
            self.assertEqual(s.title_score(t), 0, t)


if __name__ == "__main__":
    unittest.main()
