# Changelog

All notable changes are listed here. Versions follow [semantic versioning](https://semver.org/).

## [0.5.4] - 2026-12-28

- **Starter list:** 66 companies are now tagged for the *administrative-support* (34) and *laboratory* (39) families,
  so a first check for those roles reads them first.
- **Close** is now a button at the bottom right of Home, Company List, Help and About, as in a standard Windows dialog.
- **Countries** in each region are listed alphabetically down each column, then across.
- Job Match: "Type or paste additional items in the text box below each list, then click Add."
- User guide: a new Start menu picture showing the DArcane Careers entries, and the uninstall row now says it asks
  about your files.

## [0.5.3] - 2026-12-27

- **Clearer weighting labels:** *Job Title Words*, *Job Levels that are Acceptable* and *Stretch Job Levels*.
- **No false warning when choosing a role for a new job profile.** "This replaces your titles..." appeared because
  a new job profile's own name and job-list file name counted as changes. Now only what a role replaces (titles,
  levels, skills, hide words) counts, in any order, so visiting Job Match without changing anything doesn't count either.

## [0.5.2] - 2026-12-26

- **Job profiles:** look for more than one kind of work, such as admin and data analyst jobs. After the first job
  profile is saved, **Add a job profile** on Home asks for a name and goes through the four steps for it. Each job
  profile has its own settings, schedule and job list (`jobs - <name>.xlsx`, in `profiles/<name>/`); they share the
  Company List. Pick one in the **Job profile** list on Home.
- **Scheduling** (was Job Details): choose the days of the week and the time of the automatic check. On a schedule
  that skips days, each check also reads the companies set for the days skipped before it (`darcane run-scheduled`).
- **Job Match:** lists are in alphabetical order, each with **Select all** and **Deselect all**. The big employers'
  search words section is gone: Workday and Oracle sites are searched with your job titles, and the titles list warns
  that each title over 5 adds to the check time. The pay note says what a low salary does (10 off the score; the job
  stays). The weighting labels are clearer, including *Job levels you want (Responsibility level)*.
- **Location:** notes say that countries not selected still appear with a lower score, and that countries left out are
  excluded. Include this region and Clear this region sit next to the region's name.
- **Home:** each screen's heading matches its name; a **Close** link on Home, Company List, Help and About; a reminder
  to check the Company List; the job table shows up to 50 jobs marked New, scrolls (wheel, bar or drag) and can be
  made taller or shorter.

- **Updating scores after a change:** Finish without checking asks *Yes, update the scores in my existing results* or
  *No: Update the scores during my next scheduled run*, and says the changes show in the Score column. Check companies
  now no longer asks, since that check updates the scores itself.

## [0.5.1] - 2026-12-26

- **The X on a return visit to the setup steps goes back to Home** (asking to save first if something changed),
  instead of closing DArcane Careers.
- **Uninstalling asks whether to delete your files too** (settings, company list and job list). No is the default.
  A folder set with `DARCANE_HOME` is never deleted.

## [0.5.0] - 2026-12-26

- **A new DArcane Careers window.** The first launch asks four questions: **Role** (a family, then a role),
  **Job Match** (the role's titles, key and nice-to-have skills, hide words and search words as chips: click × to turn
  one off, and it turns grey so you can turn it back on; plus minimum pay, with the level and skill weighting behind a
  link), **Location** (countries and remote in one screen, with more options behind a link) and **Job Details**
  (**Check companies now** or **Finish without checking**, and an optional morning check at 04:00). There is no Save
  button: the last step saves.
- **Home:** what DArcane Careers opens on after setup. It shows when the last check finished, how many jobs are
  marked New, the Strong matches and the best jobs, with **Open job list**, **Check again** and **Change what I look
  for**. A banner says when a check is running or the last check is old.
- **Company List, Help and About** screens. The sites tools (Open in Excel, Check the list, Add a company, Start
  over) moved to Company List, with **Check everything now**, **Balance the week** and switching on the companies for
  your role's family. About shows the O*NET credit.
- **Four new roles,** so every family has at least two: *Office and facilities administration* and *Reception and
  front desk* (Administrative support), *Clinical laboratory* and *Microbiology and quality control laboratory*
  (Laboratory).
- **A DArcane Careers icon:** the Start menu entry is now **DArcane Careers** (it was DArcane Careers Setup), the
  Windows installer can put it on the desktop, and the first setup puts it there if it isn't. `darcane` with no
  command opens the window (`darcane app`).
- The window is called **DArcane Careers**, with no version number. Setup remembers the role you picked
  (`setup_role` in `profile.yaml`; the checker ignores it).
- **Master release 5** (engine): Match (Strong/Possible/Low), Score and Status lead the tracker and Link is now
  **View job**; the status list is New, Interested, Applied, Interviewing, Offer, Not applying, Closed (old words
  are carried over). New commands: `summary`, `apply-family`, `balance-days` and `run --family`.
- **83 career roles in 20 families** replace the 8 career types. They are JSON files in `app/profiles/presets/`;
  *Genetics and genomics laboratory* moves into a new *Laboratory* family. Picking a role replaces the role
  settings and never countries or pay. Career data from O*NET (CC BY 4.0), see the README.
- **Starter list:** each site now has a day and the career families it suits. 12 new employers are in the
  *New employers - to verify* group; they passed Check the list (13 others that failed were left out).
- **Setup no longer jumps when maximized** (seen on step 5): the Select all / Deselect all buttons kept moving
  between a list's title line and their own line, and the page's columns kept trading width.

## [0.4.1] - 2026-12-25

- **Job tracker shortcuts:** a **DArcane Careers jobs** entry in the Start menu (installer and script install) and
  the Linux applications menu opens `jobs.xlsx`. Setup's last step can put the same shortcut on the desktop
  (ticked the first time). It runs without a console window and explains when the first run hasn't made the
  tracker yet. Uninstalling removes the desktop shortcut; your files are kept.
- New command `darcane tracker`, which opens the job tracker.
- Groundwork for the Microsoft Store version: when run from the Store, the daily run and the shortcuts start
  the program by its Store alias (`darcane.exe`, `darcane-setup.exe`), because Windows doesn't let a
  scheduled task start a program inside the Store's install folder.

## [0.4.0] - 2026-12-23

- **State column** in the tracker, after Country: the state, province or county, written out in full. The US, Canada
  and Australia are read from names and codes (`TX`, `US-TX-Austin`, `CA-ON`, French *Californie*); other countries
  from the middle part of "City, State, Country". *Multiple* when there are several; blank when it can't be told.
- **Degree column** in the tracker, after Remote, read from the posting's text: *Required*, *Degree/Experience*
  (equivalent experience can replace the degree), *Preferred*, or blank (not mentioned, or no degree required).
  The strongest wording in a posting wins.
- Both columns are worked out when the tracker is written: no database change and no rescore. An existing
  jobs.xlsx gains them on the next run, and your tracking columns are kept.
- **Two new career types replace the combined analyst-and-admin one:** *Data analytics* and *Executive and
  administrative support*, each with its own titles, levels, skills, phrases and search words. Supply chain,
  pricing and procurement analyst titles are in *Supply chain and operations*. Existing settings files keep
  working: they hold their own copy of the titles and words, not a link to the career type.

## [0.3.3] - 2026-12-22

- **Setup lists: ticked means used**, the same as the countries steps. Unticked items are kept for next time
  (saved under `setup_unticked` at the end of profile.yaml, which the search ignores). Every list has **Select all**
  and **Deselect all** at the top; **Remove ticked** is now **Delete unticked**. This covers job titles, title words,
  levels, skills, phrases, places, search words and extra points by country. Choosing a new career type clears
  the unticked titles, levels, skills and search words.
- **Tick boxes show a tick mark on Linux** too (the Linux look drew an X, which reads as "delete").
  Windows and macOS already showed a tick mark.
- **Setup sidebar:** the logo now lines up with "Careers Setup" under it (the empty border around the
  sidebar copy of the logo is trimmed; the logo itself is unchanged).

## [0.3.2] - 2026-12-19

- **Genetics and genomics laboratory career type** in Setup step 1: cytogenetics, molecular diagnostics,
  variant interpretation, genomic analysis, assay development and bioinformatics roles. Counselor, phlebotomy,
  specimen-processing and director titles are left out; general lab areas (chemistry, blood bank and similar)
  rank lower.
- **Logo:** the DArcane logo heads the Setup window's sidebar, the installer's Welcome and Finish pages,
  the README and the user guide's new cover page.
- **Icon:** the DArcane badge is the icon for both Windows programs, the installer file, Settings > Apps,
  the Start menu shortcuts (installer and script install), the Linux menu entries and the Setup window's title bar.
  It also sits at the top right of the installer's other pages.
- **Setup lists:** in a narrow column the item count moves under the Add and Remove ticked buttons, so it is no
  longer cut off (Skills step).
- **Help button** in the Setup window's sidebar: opens the user guide installed with the program, or the guide on GitHub.

## [0.3.1] - 2026-12-16

From the master copy (release 3):

- **Security tab:** the Phenom detection line uses a regular expression, which clears the CodeQL
  "Incomplete URL substring sanitization" alert (a false positive).
- **Titles to rank lower:** new settings `lower_priority_title_terms` and `lower_priority_points` (default 15).
  A matching title stays in the tracker, loses that many points and is flagged "Lower priority".
- **IT infrastructure career type:** data-centre operations and technician titles rank lower; data-centre facility
  roles (cooling, low voltage, power delivery, commissioning, site selection and similar) are dropped.
- **Starter list:** 307 sites in eight tabs: the original list and seven groups, two of them new (Healthcare Services & Analytics, Diagnostic Labs).
  Sites that were unreachable or blocked automated reads were removed, and several sites got the right Type.
- **iCIMS reader** (Type `icims`). In testing, iCIMS sites refused automated reads, so keep them switched off.

In this package:

- Setup step 2 has a **Titles to rank lower** list and the points they lose; the text Setup asks too.
  Starting again from a career type resets them.
- User guide and README updated (new settings, Type list, site counts).

## [0.3.0] - 2026-12-16

From the master copy (release 2):

- **New site readers:** Phenom and Radancy (TalentBrew). Auto recognizes both from the page.
- **Starter list:** 283 sites (was 177), with five new groups: Manufacturing & Industrial, Healthcare & Pharma,
  Tech Startups, Logistics & Supply Chain, Energy & Utilities. Sites that didn't list jobs in testing are in
  sites-needing-work.csv.
- **Groups and days:** new Group and Day columns in sites.xlsx; `darcane run --group NAME`, `--today` and `--day`.
  A blank Day means every day, so existing lists work as before.
- **Quiet sites:** a site with no matching job for 90 days is checked weekly instead of daily, and goes back to daily
  as soon as it has a match (`run.quiet_after_days`, `run.quiet_check_days`, `--include-quiet`).
- **Retired addresses:** jobs from site URLs that are no longer in sites.xlsx are closed at the start of each run.
- **Cleanups:** HTML entities in titles are decoded, and the same job under several language paths shows once.
- **jsonapi POST feeds:** `POST https://host/api?page={page} | {"json": "body"}` in the URL column.
- **Three new career types** in Setup step 1: Software engineering, Finance and accounting, Supply chain and operations.

In this package:

- The daily run uses `run --today`, so it follows the Day column. Saving in Setup updates a daily run set up by an
  older version.
- The shared list's new groups fill the Group column. Check the list reports Day values it doesn't understand.
- POST feed addresses are kept as written when sites are added or checked.
- User guide and README: new site types, groups and days, quiet sites, retired addresses, run times.

## [0.2.2] - 2026-12-15

- Windows setup program: sites of Type `playwright` failed with "Executable doesn't exist", even after downloading
  the browser engine. The packaged app looked for the engine inside its program folder, while the download put it in
  the usual per-user folder (`%LOCALAPPDATA%\ms-playwright`). Both now use the per-user folder, so the engine also
  survives upgrades.
- User guide: where the browser engine is kept, and how to remove it; how to run commands with the Windows setup
  program (full path, in quotes); the Edge "Keep anyway" steps and screenshots as they appear on Windows 11.

## [0.2.1] - 2026-12-15

Fixes from the first Windows 11 test of the Setup window.

- Step 11 (Daily run and finish) was squeezed into a thin strip after visiting step 10. Fixed.
- Step 10 (Sites list): **Start over with a new list...** swaps your list for the shared list or an empty one.
  The old list is copied to the backups folder first, and **Keep the list I had** puts it back.
- The item count under each list now updates as you type.
- The folder shown under "Your files are in" breaks at a folder name instead of mid-word.
- Two backups made in the same second no longer overwrite each other.
- User guide: screenshots of the installer, the Start menu and the Setup window taken on Windows 11.

## [0.2.0] - 2026-12-15

Setup now opens in a window, based on tester feedback on the text version.

- **Setup window** (Windows, macOS, Linux): 11 steps, each headed "Step N of 11" with instructions under it.
  Back and Next on every step, and a list of steps on the left to jump to any of them.
- One box per job title, skill or word. Tick boxes and **Remove ticked** to remove items. Enter adds another box.
- Countries are picked region by region, with **Tick every country** for "everywhere except a few".
  Regions are spelled out: North America, Latin America, European Union, Europe (non-EU), Middle East, Africa,
  South & Central Asia, Southeast Asia, East Asia and Oceania.
- On-screen explanations of how skills and levels score, and of remote versus work-from-anywhere jobs.
- Sites list step: Open in Excel, Check the list, and add one site, with every instruction on screen.
- Starting again from a career type replaces titles, levels, skills and search words, and keeps everything else.
- Windows setup program: a separate `DarcaneCareersSetup.exe` opens the Setup window without a console window.
- The text Setup stays for computers without a screen (`darcane setup --text`). Fixed: `-2,-5` and `-2 5` now remove
  items 2 and 5 (before, only 2 or nothing), and extra spaces and stray leading marks are tidied away.
- User guide: the Setup chapter is rewritten for the window, with new screenshots.
- Regions and countries (from the master copy): the tracker's Region column uses the 10 spelled-out regions, and
  postings naming only a broad area show it spelled out ("Europe, Middle East & Africa"). All 197 countries are
  recognised. Turkey is now Türkiye; Hong Kong SAR and Macao SAR are separate from China (if you leave out China,
  leave them out too). Fixed: Northern Ireland showed as Ireland, and New Mexico as Mexico. Country names in
  profiles accept the old spellings (Turkey, Hong Kong, Macau).

## [0.1.0] - 2026-12-15

First public release.

- Reads career sites on Greenhouse, Lever, Ashby, Workday, SmartRecruiters, Workable, Recruitee, Oracle Cloud HCM,
  Eightfold, SAP SuccessFactors and Adecco, plus ordinary careers pages and JavaScript-only sites (Playwright).
- Site tools: `check`, `diagnose` and `discover` explain why a site returns nothing and suggest fixes.
- Adecco country sites: 35 countries, each replaying the request Adecco's own site makes (`app/adecco_regions.json`).
- Starter list of 177 company career sites that returned jobs in testing, plus 126 that need work.
- Local, deterministic scoring by title, level, skills, location, countries and remote work.
  Country names match in any case and accept common aliases (UK, USA, UAE, Holland, Czech Republic, Korea);
  unrecognised names print a warning. Setup also checks names as you type them.
- A run re-ranks everything by itself when any scoring setting has changed.
- Excel tracker that keeps your Status, Applied Date, Follow-up, Contact and Notes between runs.
- DArcane Careers Setup: a rerunnable question-and-answer setup with starting points for IT leadership and analyst
  roles, profile backups, and a summary of changes before saving.
- Sites list tools: add a site by URL with platform detection, open in Excel, check for problems, export to CSV.
- Daily automatic run (Windows Task Scheduler, cron on macOS and Linux).
- Installers: Windows setup program, Windows script installer for locked-down PCs, macOS/Linux script installer.
- User guide in Markdown, Word and PDF.
