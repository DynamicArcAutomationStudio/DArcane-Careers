"""The `tracker` command and the desktop shortcut to the job tracker."""
import argparse
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import jobhunt  # noqa: E402
import setup_wizard as sw  # noqa: E402
import shortcuts  # noqa: E402


class Tracker(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.env = mock.patch.dict(os.environ, {"DARCANE_HOME": str(self.tmp)})
        self.env.start()
        self.profile = self.tmp / "profile.yaml"
        presets = dict((p.stem, p) for _, p in sw.presets())
        sw.save(sw.new_profile(presets["data-analytics-bi--data-analyst"]), self.profile)

    def tearDown(self):
        self.env.stop()

    def run_tracker(self):
        with mock.patch.object(shortcuts, "tell") as tell, mock.patch("sitetool.open_file") as opened:
            code = jobhunt.cmd_tracker(argparse.Namespace(profile=str(self.profile)))
        return code, tell, opened

    def test_no_tracker_yet_explains_the_first_run(self):
        code, tell, opened = self.run_tracker()
        self.assertEqual(code, 1)
        opened.assert_not_called()
        self.assertIn("first run", tell.call_args[0][0])

    def test_opens_the_tracker(self):
        out = jobhunt.load_profile(str(self.profile))["_paths"]["out"]
        Path(out).write_bytes(b"")
        code, tell, opened = self.run_tracker()
        self.assertEqual(code, 0)
        opened.assert_called_once_with(out)
        tell.assert_not_called()

    def test_no_settings_yet(self):
        self.profile.unlink()
        code, tell, _ = self.run_tracker()
        self.assertEqual(code, 1)
        self.assertIn("Setup", tell.call_args[0][0])


@unittest.skipIf(sys.platform.startswith("win") or sys.platform == "darwin", "the Linux desktop entry")
class DesktopShortcut(unittest.TestCase):
    def test_make_and_remove(self):
        desk = Path(tempfile.mkdtemp()) / "My Desktop"
        profile = Path(tempfile.mkdtemp()) / "profile.yaml"
        with mock.patch.object(shortcuts, "desktop_dir", return_value=desk):
            self.assertFalse(shortcuts.has_shortcut())
            path = shortcuts.make_shortcut(profile)
            text = path.read_text(encoding="utf-8")
            self.assertIn("Name=DArcane Careers jobs", text)
            self.assertIn("Terminal=false", text, "opens without a terminal window")
            self.assertIn('"tracker"', text)
            self.assertIn(f'"{profile}"', text)
            self.assertTrue(os.access(path, os.X_OK))
            self.assertTrue(shortcuts.has_shortcut())
            shortcuts.remove_shortcut()
            self.assertFalse(shortcuts.has_shortcut())

    def test_runs_without_a_console(self):
        cmd = shortcuts.gui_command("tracker")
        self.assertEqual(cmd[-1], "tracker")
        self.assertTrue(cmd[1].endswith("jobhunt.py"))


class StorePackage(unittest.TestCase):
    """From the Store, the daily run and the shortcuts start the program by its Store alias."""

    def test_aliases_are_used(self):
        import paths
        exe = r"C:\Program Files\WindowsApps\DynamicArcGroup.DArcaneCareers_0.4.1.0_x64__abc\DarcaneCareers.exe"
        with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(sys, "executable", exe), \
                mock.patch.dict(os.environ, {"LOCALAPPDATA": r"C:\Users\me\AppData\Local"}):
            self.assertTrue(paths.store_package())
            run = paths.self_command("run", "--today")
            self.assertTrue(run[0].endswith("WindowsApps" + os.sep + "darcane.exe") or run[0].endswith("darcane.exe"))
            self.assertIn("Microsoft", run[0])
            self.assertEqual(run[1:], ["run", "--today"])
            self.assertTrue(shortcuts.gui_command("tracker")[0].endswith("darcane-setup.exe"))

    def test_normal_installs_do_not(self):
        import paths
        exe = r"C:\Users\me\AppData\Local\Programs\DArcane Careers\DarcaneCareers.exe"
        with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(sys, "executable", exe):
            self.assertFalse(paths.store_package())
            self.assertEqual(paths.self_command("run")[0], exe)


class Installers(unittest.TestCase):
    def test_start_menu_entries(self):
        iss = (ROOT / "installer" / "darcane.iss").read_text(encoding="utf-8")
        self.assertIn('Name: "{group}\\DArcane Careers jobs"; Filename: "{app}\\DarcaneCareersSetup.exe"; '
                      'Parameters: "tracker"', iss)
        self.assertIn('{userdesktop}\\DArcane Careers jobs.lnk', iss, "uninstall removes the desktop shortcut")
        self.assertIn("tracker", (ROOT / "installer" / "install.ps1").read_text(encoding="utf-8"))
        self.assertIn("darcane-careers-tracker.desktop", (ROOT / "installer" / "uninstall.sh").read_text(encoding="utf-8"))

    def test_the_darcane_careers_icon(self):
        """The main entry opens the window (setup, then the daily home); the old Setup entry is removed."""
        iss = (ROOT / "installer" / "darcane.iss").read_text(encoding="utf-8")
        self.assertIn('Name: "{group}\\DArcane Careers"; Filename: "{app}\\DarcaneCareersSetup.exe"', iss)
        self.assertIn('Name: "{userdesktop}\\DArcane Careers"; Filename: "{app}\\DarcaneCareersSetup.exe"', iss)
        self.assertIn('Tasks: desktopicon', iss)
        self.assertIn('Type: files; Name: "{group}\\DArcane Careers Setup.lnk"', iss)
        self.assertIn('{userdesktop}\\DArcane Careers.lnk', iss)
        self.assertIn('Add-Shortcut "DArcane Careers" $RunPythonW "`"$script`" app"', (ROOT / "installer" / "install.ps1").read_text(encoding="utf-8"))
        self.assertIn('"DArcane Careers:app:', (ROOT / "installer" / "install.sh").read_text(encoding="utf-8"))
        self.assertIn("darcane-careers-app.desktop", (ROOT / "installer" / "uninstall.sh").read_text(encoding="utf-8"))

    def test_uninstall_offers_to_delete_the_files(self):
        iss = (ROOT / "installer" / "darcane.iss").read_text(encoding="utf-8")
        self.assertIn("procedure CurUninstallStepChanged", iss)
        self.assertIn("MB_DEFBUTTON2", iss, "No is the default")
        self.assertIn("GetEnv('DARCANE_HOME') <> ''", iss, "a folder of the person's own choosing is never deleted")
        self.assertIn("{%USERPROFILE}\\DarcaneCareers", iss)
        ps1 = (ROOT / "installer" / "uninstall.ps1").read_text(encoding="utf-8")
        self.assertIn('if ($wipe -eq "yes")', ps1)
        self.assertIn("-not $env:DARCANE_HOME", ps1)
        sh = (ROOT / "installer" / "uninstall.sh").read_text(encoding="utf-8")
        self.assertIn('if [ "$wipe" = yes ]', sh)
        self.assertIn('[ -z "${DARCANE_HOME:-}" ]', sh)

    def test_app_shortcut_opens_the_window(self):
        import shortcuts
        with mock.patch.object(shortcuts, "desktop_dir", return_value=Path(tempfile.mkdtemp())), \
             mock.patch.object(shortcuts, "WINDOWS", False), mock.patch.object(shortcuts.sys, "platform", "linux"):
            path = shortcuts.make_app_shortcut("/x/profile.yaml")
            text = path.read_text(encoding="utf-8")
            self.assertEqual(path.name, "darcane-careers.desktop")
            self.assertIn("Name=DArcane Careers\n", text)
            self.assertNotIn("tracker", text.split("Exec=")[1].split("\n")[0])
            self.assertTrue(shortcuts.has_app_shortcut())


if __name__ == "__main__":
    unittest.main()
