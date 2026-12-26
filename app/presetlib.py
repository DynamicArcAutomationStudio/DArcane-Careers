"""Career presets: one JSON file per role in a presets/ folder. See presets/README.md for the file format.

The setup window lists families and roles with load_catalog(), and when the user picks a role it calls
values_for() to get the profile settings to write. Only titles, level words, skills, exclusions and the
Workday/Oracle search words are in a preset. Countries, pay and scheduling are never touched.
"""
import json
from pathlib import Path

CUSTOM_FILE = "_custom.json"
# profile.yaml keys that a role replaces when it is picked. Everything else in the profile is left alone.
REPLACED_KEYS = ("target_titles", "title_keywords", "seniority_preferred", "seniority_acceptable", "seniority_stretch",
                 "it_audit_contributor", "allow_audit_titles", "avoid_title_terms", "lower_priority_title_terms", "keywords_must",
                 "keywords_nice", "avoid_description_terms", "workday_search_terms", "lower_priority_points")
SCALAR_DEFAULTS = {"it_audit_contributor": False, "allow_audit_titles": False, "lower_priority_points": 15}
LIST_KEYS = tuple(k for k in REPLACED_KEYS if k not in SCALAR_DEFAULTS)


def read_preset(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def problems(preset):
    """Plain-language list of what is wrong with a preset dict (empty list = fine). Used by the tests and by contributors."""
    out = []
    for k in ("schema", "family", "family_id", "role", "role_id", "description", "examples", "values"):
        if k not in preset:
            out.append(f"missing '{k}'")
    vals = preset.get("values") or {}
    if not vals.get("target_titles"):
        out.append("values.target_titles is empty")
    if not vals.get("title_keywords"):
        out.append("values.title_keywords is empty")
    for k in vals:
        if k not in REPLACED_KEYS:
            out.append(f"values.{k} is not a setting a preset may change")
        elif k in LIST_KEYS and not isinstance(vals[k], list):
            out.append(f"values.{k} must be a list")
    return out


def load_catalog(presets_dir):
    """-> {'families': [{'id', 'name', 'roles': [{'id', 'name', 'description', 'examples', 'titles', 'file'}]}],
           'custom': {...} or None}.  Families and roles are sorted by name; the custom (start from scratch) entry is separate
    so the window can pin it at the bottom of the list."""
    presets_dir = Path(presets_dir)
    fams = {}
    custom = None
    for p in sorted(presets_dir.glob("*.json")):
        d = read_preset(p)
        if p.name == CUSTOM_FILE:
            custom = {"id": "custom", "name": d.get("family", "Custom / Start from scratch"), "description": d.get("description", ""),
                      "file": str(p)}
            continue
        f = fams.setdefault(d["family_id"], {"id": d["family_id"], "name": d["family"], "roles": []})
        f["roles"].append({"id": d["role_id"], "name": d["role"], "description": d["description"], "examples": d["examples"],
                           "titles": len((d.get("values") or {}).get("target_titles") or []), "file": str(p)})
    out = sorted(fams.values(), key=lambda f: f["name"].lower())
    for f in out:
        f["roles"].sort(key=lambda r: r["name"].lower())
    return {"families": out, "custom": custom}


def values_for(preset_file, presets_dir=None):
    """The profile settings to write when this role is picked: the role's own values, with the shared default
    exclusion words (from _custom.json) merged into avoid_title_terms. Never contains countries or pay."""
    preset = read_preset(preset_file)
    vals = {k: [] for k in LIST_KEYS}              # a role REPLACES these settings, so anything it does not mention is cleared
    vals.update(SCALAR_DEFAULTS)
    vals.update({k: (list(v) if isinstance(v, list) else v) for k, v in (preset.get("values") or {}).items()})
    base = Path(presets_dir) if presets_dir else Path(preset_file).parent
    custom = base / CUSTOM_FILE
    if custom.exists() and Path(preset_file).name != CUSTOM_FILE:
        keep = {str(x).lower() for x in preset.get("allow_terms") or []}      # e.g. 'student' for student-services roles
        defaults = [d for d in ((read_preset(custom).get("values") or {}).get("avoid_title_terms") or []) if d.lower() not in keep]
        seen, merged = set(), []
        for t in list(vals.get("avoid_title_terms") or []) + list(defaults):
            if t.lower() not in seen:
                seen.add(t.lower())
                merged.append(t)
        vals["avoid_title_terms"] = merged
    return vals


def blank_values(presets_dir):
    """Values for 'Custom / Start from scratch': empty positive lists and the default exclusion words."""
    custom = Path(presets_dir) / CUSTOM_FILE
    vals = (read_preset(custom).get("values") or {}) if custom.exists() else {}
    out = {k: [] for k in LIST_KEYS}
    out.update(SCALAR_DEFAULTS)
    out.update({k: (list(v) if isinstance(v, list) else v) for k, v in vals.items()})
    return out


def add_items(existing, text):
    """Bulk add: split pasted text on lines, commas or semicolons; trim; drop blanks and duplicates (any case),
    including ones already in the list. -> (new list, number added, number skipped)."""
    import re
    have = {str(x).strip().lower() for x in existing}
    new, skipped = list(existing), 0
    for part in re.split(r"[\r\n,;]+", text or ""):
        t = part.strip().strip("•*-\u2022 \t")
        if not t:
            continue
        if t.lower() in have:
            skipped += 1
            continue
        have.add(t.lower())
        new.append(t)
    return new, len(new) - len(existing), skipped
