# Career presets

Each file in this folder is one **role** that a person can pick in Setup (Career family, then Role).
Picking a role fills in job titles, level words, skills, hide-a-job words and the Workday/Oracle search words.
Countries, pay and scheduling are never changed by a preset.

You can add or improve a role with a pull request. You do not need to touch any program code: copy an existing file,
edit it, and run the tests (`python -m unittest discover -s tests`).

## File name

`<family_id>--<role_id>.json`, all lower case, letters, digits and hyphens. Example: `finance-accounting--tax.json`.
Roles with the same `family_id` and the same `family` text appear together under one family.
`_custom.json` is special: it is the "Custom / Start from scratch" entry and holds the default hide-a-job words.

## Format

```json
{
  "schema": 1,
  "family": "Finance and accounting",
  "family_id": "finance-accounting",
  "role": "Tax",
  "role_id": "tax",
  "description": "Corporate, individual and indirect tax.",
  "examples": ["Tax Accountant", "Tax Analyst", "Senior Tax Accountant"],
  "allow_terms": [],
  "values": {
    "target_titles": ["Tax Accountant", "..."],
    "title_keywords": ["tax accountant", "..."],
    "seniority_preferred": ["senior", "lead"],
    "seniority_acceptable": ["associate", "analyst"],
    "seniority_stretch": ["director", "vp"],
    "avoid_title_terms": ["software engineer", "nurse"],
    "keywords_must": ["tax compliance", "cpa"],
    "keywords_nice": ["sales tax", "irs"],
    "workday_search_terms": ["tax accountant", "tax analyst"]
  }
}
```

| Field | Meaning |
|---|---|
| `schema` | Always `1` for now. |
| `family`, `family_id` | The group shown in the left list, and its id. |
| `role`, `role_id` | The role shown in the right list, and its id. |
| `description` | One sentence, ending with a full stop, shown under the role. |
| `examples` | Three typical titles shown as examples. |
| `allow_terms` | Optional. Default hide-a-job words that must **not** apply to this role (for example `["student"]` for student-services roles). |
| `values.target_titles` | The job titles you want, the way postings write them. A posting whose title contains one of these scores a full title match, so `Accountant` also finds `Senior Accountant II`. New roles use **ten** titles. |
| `values.title_keywords` | Words that earn partial credit in a title, but only together with a level word. |
| `values.seniority_*` | Level words: wanted, fine, and shown a little lower. |
| `values.avoid_title_terms` | Words that rule a title out for this role. The shared defaults from `_custom.json` (intern, trainee, and so on) are added automatically. |
| `values.keywords_must` / `keywords_nice` | Skills looked for in the description. `must` counts double. |
| `values.workday_search_terms` | Words searched on large Workday and Oracle career sites. |
| `values.allow_audit_titles` | Optional `true`: audit titles are the target (internal audit, security audit). Without it, audit titles are dropped. |
| `values.it_audit_contributor`, `values.lower_priority_*`, `values.avoid_description_terms` | Optional, as in `profile.yaml`. |

A preset may only set the keys listed above. The tests reject anything else.

## Rules of thumb
- Matching is by whole words, any case. `Buyer` matches `Senior Buyer`, not `Buyers Guide Editor`.
- Do not use a word as a title that is also a level word elsewhere (use `School Principal`, not `Principal`).
- Keep `avoid_title_terms` short and unambiguous. A word there hides every title that contains it.
- No personal data, no company names, no personal preferences. A preset is a starting point for everyone.
- The tests check that every title in a role is found by that role itself, that the role's own exclusion words do not
  hide its own titles, and that unrelated titles (nurse, driver, cook, barista) do not match.

## Data sources and credit
Occupation codes and titles were checked against the O*NET database. This product includes information from the
O*NET Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the
CC BY 4.0 license. O*NET is a trademark of USDOL/ETA. DArcane Careers has modified this information.
USDOL/ETA has not approved, endorsed, or tested these modifications. See `ATTRIBUTION.txt`.
