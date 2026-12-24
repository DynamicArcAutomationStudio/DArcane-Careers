"""Shortcuts to the job tracker (jobs.xlsx).

The `tracker` command opens jobs.xlsx. The desktop shortcut that Setup can make, and the Start menu entry the
installers add, run that command through the windowed Setup program, so no console window flashes up and a
friendly message appears when there is no tracker yet.
"""
import os
import shlex
import subprocess
import sys
from pathlib import Path

import paths

WINDOWS = sys.platform.startswith("win")
NAME = "DArcane Careers jobs"
DESCRIPTION = "Open your DArcane Careers job tracker (jobs.xlsx)"


def gui_command(*args):
    """The command line that starts DArcane Careers without a console window."""
    if paths.store_package():
        return [str(paths.store_alias("setup")), *args]
    exe = Path(sys.executable)
    if paths.frozen():
        if not exe.stem.lower().endswith("setup"):
            exe = exe.with_name("DarcaneCareersSetup" + exe.suffix)
        return [str(exe), *args]
    if WINDOWS and exe.name.lower() == "python.exe" and exe.with_name("pythonw.exe").exists():
        exe = exe.with_name("pythonw.exe")
    return [str(exe), str(paths.SCRIPT_DIR / "jobhunt.py"), *args]


def desktop_dir():
    """The desktop folder, also when Windows keeps it somewhere else, such as in OneDrive."""
    if WINDOWS:
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf) == 0 and buf.value:  # CSIDL_DESKTOPDIRECTORY
            return Path(buf.value)
    elif sys.platform != "darwin":
        try:
            out = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, check=False).stdout.strip()
            if out:
                return Path(out)
        except FileNotFoundError:
            pass
    return Path.home() / "Desktop"


def shortcut_path():
    folder = desktop_dir()
    if WINDOWS:
        return folder / f"{NAME}.lnk"
    if sys.platform == "darwin":
        return folder / f"{NAME}.command"
    return folder / "darcane-careers-jobs.desktop"


def has_shortcut():
    return shortcut_path().exists()


def _desktop_quote(arg):
    return '"' + arg.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("`", "\\`") + '"'


def make_shortcut(profile_path):
    """Put a shortcut to the job tracker on the desktop. Returns its path; raises OSError if it can't."""
    cmd = gui_command("--profile", str(profile_path), "tracker")
    path = shortcut_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if WINDOWS:
        script = ("$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:DARCANE_LNK); "
                  "$s.TargetPath = $env:DARCANE_EXE; $s.Arguments = $env:DARCANE_ARGS; "
                  "$s.WorkingDirectory = $env:DARCANE_DIR; $s.Description = $env:DARCANE_DESC; "
                  "if (Test-Path $env:DARCANE_ICON) { $s.IconLocation = $env:DARCANE_ICON + ',0' }; $s.Save()")
        env = {**os.environ, "DARCANE_LNK": str(path), "DARCANE_EXE": cmd[0],
               "DARCANE_ARGS": subprocess.list2cmdline(cmd[1:]), "DARCANE_DIR": str(Path(profile_path).parent),
               "DARCANE_DESC": DESCRIPTION, "DARCANE_ICON": str(paths.resource("assets", "darcane.ico"))}
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], env=env,
                           capture_output=True, text=True, check=False, **paths.no_window())
        if r.returncode or not path.exists():
            raise OSError((r.stderr or r.stdout).strip() or "Windows did not make the shortcut")
    elif sys.platform == "darwin":
        path.write_text("#!/bin/sh\n" + " ".join(shlex.quote(c) for c in cmd) + "\n", encoding="utf-8")
        path.chmod(0o755)
    else:
        path.write_text("[Desktop Entry]\nType=Application\n"
                        f"Name={NAME}\nComment={DESCRIPTION}\n"
                        f"Exec={' '.join(_desktop_quote(c) for c in cmd)}\n"
                        f"Icon={paths.resource('assets', 'darcane.png')}\nTerminal=false\n", encoding="utf-8")
        path.chmod(0o755)
    return path


def remove_shortcut():
    path = shortcut_path()
    if path.exists():
        path.unlink()


def tell(message, title="DArcane Careers"):
    """Show a message in a small window when there is no console to print it to."""
    if paths.setup_app() or (WINDOWS and Path(sys.executable).name.lower() == "pythonw.exe") or not sys.stdout:
        try:
            import tkinter as tk
            from tkinter import messagebox
            root = tk.Tk()
            root.withdraw()
            messagebox.showinfo(title, message, parent=root)
            root.destroy()
            return
        except Exception:  # noqa: BLE001,S110 - no window possible: fall back to printing
            pass
    print(message)
