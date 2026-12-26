"""Job profiles: several searches side by side, such as "Admin" and "Data analyst".

The first job profile is the one every install has: DarcaneCareers/profile.yaml, with jobs.xlsx next to it.
Each extra job profile gets its own folder, DarcaneCareers/profiles/<name>/, holding its own profile.yaml,
jobhunt.db, "jobs - <name>.xlsx", last_run.json and logs. Every job profile reads the same company list
(DarcaneCareers/sites.xlsx). The checker runs on one profile at a time, exactly as before.
"""
import os
import re
from pathlib import Path

import paths
import setup_wizard as sw

NAME_KEY = "setup_profile_name"   # Setup only: the job profile's name. The checker ignores it.
FIRST_NAME = "My jobs"            # shown for the first profile until it is given a name
FOLDER = "profiles"


def data_root(profile_path=None):
    """The main DarcaneCareers folder (where the first profile and the company list live)."""
    if profile_path is None:
        return paths.data_dir()
    p = Path(os.path.abspath(profile_path))  # not resolve(): keep the folder as given (Windows short names stay short)
    return p.parent.parent.parent if p.parent.parent.name == FOLDER else p.parent


def name_of(profile_path, prof=None):
    """A job profile's name, from its settings, or from its folder."""
    try:
        prof = prof if prof is not None else sw.load(profile_path)
        name = str(prof.get(NAME_KEY) or "").strip()
    except Exception:  # a damaged file: fall back to the folder name
        name = ""
    if name:
        return name
    p = Path(profile_path)
    return p.parent.name if p.parent.parent.name == FOLDER else FIRST_NAME


def list_profiles(root=None):
    """[(name, profile path)]: the first profile (if it exists), then the extra ones by name."""
    root = Path(root) if root else paths.data_dir()
    out = []
    first = root / "profile.yaml"
    if first.exists():
        out.append((name_of(first), first))
    extra = sorted((p for p in (root / FOLDER).glob("*/profile.yaml")), key=lambda p: name_of(p).lower())
    out += [(name_of(p), p) for p in extra]
    return out


def slug(name):
    """A folder- and file-safe version of a name: letters, digits, spaces and . _ - only."""
    s = re.sub(r"[^\w .-]+", "", str(name), flags=re.UNICODE).strip(" .")
    return re.sub(r"\s+", " ", s)[:40]


def check_name(name, root=None):
    """None if the name can be used for a new job profile, otherwise the reason it can't."""
    name = str(name or "").strip()
    if not slug(name):
        return "Type a name using letters or numbers, for example Data analyst."
    taken = {n.lower() for n, _ in list_profiles(root)} | {FIRST_NAME.lower()}
    if name.lower() in taken or slug(name).lower() in {p.parent.name.lower() for _, p in list_profiles(root)}:
        return f"You already have a job profile called {name}."
    return None


def new_profile_path(name, root=None):
    """Where a new job profile's settings go (the folder is made)."""
    root = Path(root) if root else paths.data_dir()
    folder = root / FOLDER / slug(name)
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "profile.yaml"


def prepare(prof, name, profile_path):
    """Give a new job profile its name, its own job list name, and the shared company list."""
    root = data_root(profile_path)
    sw.put(prof, (NAME_KEY,), str(name).strip())
    sw.put(prof, ("files", "output_file"), f"jobs - {slug(name)}.xlsx")
    sw.put(prof, ("files", "sites_file"), str(root / "sites.xlsx"))
    return prof


def is_extra(profile_path):
    return Path(profile_path).parent.parent.name == FOLDER
