---
title: DArcane Careers User Guide
subtitle: Find jobs on company career sites and rank them for you
---

# About this guide

DArcane Careers checks the career pages of the companies you choose, scores every job against what you are
looking for, and keeps the best matches in an Excel tracker on your own computer.

This guide covers:

- **Installing** on Windows, macOS and Linux, including the security warnings you may see
- **Setting up** what you are looking for, and changing it later
- **Daily use** of the tracker
- **Troubleshooting**
- **Reference** for advanced users: every file, setting and column

DArcane Careers is free software under the GNU General Public License v3. It comes with **no warranty**.
Support is through GitHub only (see [Getting help](#getting-help)).

# Before you start

| You need | Details |
|---|---|
| A computer | **Windows 11**; Windows 10 works but is best effort. **macOS 14 (Sonoma)** or newer. **Linux:** Ubuntu 22.04, 24.04 or 26.04, or Debian 12 or 13. |
| Disk space | About 200 MB for the program. About 150 MB more for the optional browser engine. |
| Internet | To install, and each time DArcane Careers checks the career sites. |
| Excel, or another spreadsheet app | To read your tracker. LibreOffice and Numbers also work. Google Sheets can open it after you upload it. |
| Python 3.11 or newer | **Only** for the script installers (company Windows PCs, macOS, Linux). The Windows setup program includes everything it needs. |

**Which installer?**

| Your computer | Use |
|---|---|
| Your own Windows PC | [The Windows setup program](#windows-setup-program) |
| A company Windows PC, or the setup program was blocked | [The Windows script installer](#windows-script-installer) |
| Mac | [macOS](#macos) |
| Linux | [Linux](#linux) |

# Installing

All installers work without administrator rights and install for your user account only.
Your own files always go in a folder called **DarcaneCareers** in your home folder, which updates and uninstalling never touch.
Your home folder is the folder named after your user account. For example, for a user named user12:

| Computer | Your files |
|---|---|
| Windows | `C:\Users\user12\DarcaneCareers` |
| Mac | `/Users/user12/DarcaneCareers` |
| Linux | `/home/user12/DarcaneCareers` |

## Windows setup program

1. Go to the project's **Releases** page on GitHub and download `DArcane-Careers-Setup-<version>.exe`.

2. **Your browser may warn you** that the file "isn't commonly downloaded". This happens with any new program that
   few people have downloaded yet. In Microsoft Edge:

   - In the **Downloads** list, select **…** next to the file, then **Keep**.

     ![Browser download warning](images/win-edge-download.png)

   - A box opens: *Make sure you trust … before you open it*. Select the arrow beside **Delete**, then **Keep anyway**.

     ![Keep anyway](images/win-edge-keep-anyway.png)

3. Double-click the downloaded file. Windows may also show a blue box titled **Windows protected your PC**
   (often it doesn't, once Edge has kept the file).
   This is Microsoft Defender SmartScreen. It appears because the installer is not code-signed, which costs money
   every year that a free project doesn't have. Select **More info**, check that the app name is the DArcane Careers setup file,
   then select **Run anyway**.

   If you want to be sure the file is genuine, compare its checksum with the release's `SHA256SUMS.txt`.
   In PowerShell: `Get-FileHash .\DArcane-Careers-Setup-<version>.exe`

4. Follow the installer: accept the license, then **Install**. Leave **Start DArcane Careers now** ticked and select **Finish**. The installer can also put a DArcane Careers icon on the desktop.

   ![The DArcane Careers installer](images/win-installer.png)

5. DArcane Careers opens in a window. Continue with [Setting up DArcane Careers](#setting-up-darcane-careers).

The installer adds a **DArcane Careers** folder to your Start menu:

| Item | What it does |
|---|---|
| DArcane Careers | Opens Home: your new jobs, Check again, Change what I look for, Company List. The first time, it opens the setup |
| DArcane Careers Run now | Check all career sites now |
| DArcane Careers jobs | Opens your job list, `jobs.xlsx`. To pin it to the taskbar, right-click it and choose **Pin to taskbar** |
| My DArcane Careers files | Opens your DarcaneCareers folder with your job list |
| DArcane Careers User Guide | This guide |
| Uninstall DArcane Careers | Removes the program, then asks whether to delete your files too (No keeps them) |

You can also type **darcane** in the Start menu search box to find them. Choose **Pin to Start** or **Pin to taskbar** on **DArcane Careers** to keep it handy.

![DArcane Careers in the Start menu](images/win-start-menu.png)

**If Windows blocks it completely:** on company PCs you may see *"This app has been blocked by your system administrator"*
or *"Your organization used App Control for Business to block this app"*. There is no button to get past these, and you
should not try. Use the [Windows script installer](#windows-script-installer) instead, or ask your IT team.

## Windows script installer

Use this on company PCs, or if the setup program was blocked. It installs the same DArcane Careers using Python.

**Step 1: install Python** (skip if you already have Python 3.11 or newer)

1. Go to <https://www.python.org/downloads/> and download the newest Python for Windows.
2. Run it. On the first screen, **tick "Add python.exe to PATH"**, then select **Install Now**.
3. If your company PC does not let you install Python, ask your IT team for Python 3.11 or newer.

**Step 2: install DArcane Careers**

1. On the project's **Releases** page, download `darcane-careers-<version>.zip`.
2. Right-click the zip file, select **Extract All…**, then **Extract**.
3. In the extracted folder, open **installer** and double-click **install.cmd**.
4. A black window shows the progress. The first install downloads the libraries DArcane Careers uses and takes a minute or two.
5. DArcane Careers opens when it's done.

The script installer adds the same Start menu items as the setup program, except the user guide.

**Messages you may see**

| Message | What it means | What to do |
|---|---|---|
| *Windows protected your PC* when opening install.cmd | SmartScreen, as above | **More info → Run anyway** |
| *Python 3.11 or newer was not found* | Python is missing, too old, or not on PATH | Do step 1, then close the window and run install.cmd again |
| *Python was not found; run without arguments to install from the Microsoft Store* | Typing `python` opened Windows' shortcut to the Store, not real Python | Install Python from python.org as in step 1 |
| *running scripts is disabled on this system* | You ran `install.ps1` directly, and PowerShell blocks scripts by default | Double-click **install.cmd** instead. It allows the script for this one run only |
| *A private environment could not run on this PC* | Company security blocks programs in your user folders | Nothing. The installer switches to another method by itself |
| *This program is blocked by group policy* | Company security blocks Python itself | Ask your IT team; DArcane Careers cannot run without Python |
| Errors mentioning *SSL*, *certificate* or *proxy* | A company network is inspecting web traffic | Try from a home network, or ask IT for the proxy settings for Python's pip |

## macOS

1. Install Python 3.11 or newer from <https://www.python.org/downloads/> (the macOS installer).
   The `python3` that comes with macOS is too old.
2. On the project's **Releases** page, download `darcane-careers-<version>.zip`, then double-click it in **Downloads** to unzip it.
3. Open **Terminal** (Applications → Utilities → Terminal) and type, pressing Return after each line:

   ```sh
   cd ~/Downloads/darcane-careers-*
   sh installer/install.sh
   ```

4. DArcane Careers opens when the install is done.

You'll find **DArcane Careers** and **DArcane Careers Run now** in **Applications → DArcane Careers** in your home folder. Double-click them.
They open in Terminal; Setup then opens its own window. The `darcane` command is in `~/.local/bin`.
If Setup asks its questions in Terminal instead of opening a window, your Python has no Tk; see [Troubleshooting](#troubleshooting).

On a Mac, the daily run only happens if the Mac is awake at that time.

## Linux

1. Install Python and its environment tool. On Ubuntu or Debian:

   ```sh
   sudo apt install python3 python3-venv python3-tk
   ```

   `python3-tk` lets Setup open a window. Without it, Setup asks its questions in the terminal.

2. Download `darcane-careers-<version>.zip` from **Releases**, unzip it, and in a terminal run `sh installer/install.sh` from that folder.
3. **DArcane Careers** and **DArcane Careers Run now** appear in your applications menu. The command is `~/.local/bin/darcane`.

The browser engine needs some system libraries on Linux. If browser-type sites fail, install them once with:

```sh
sudo ~/.local/share/darcane-careers/venv/bin/python -m playwright install-deps chromium
```

## Installing with one command

People who are comfortable in a terminal can install the newest version without downloading anything by hand.
The commands are in the project's README. They download and run the same installer scripts.

# Setting up DArcane Careers

Open **DArcane Careers** from the Start menu, the desktop icon or your applications menu. The first time, it asks
four questions and writes your answers to `profile.yaml` in your DarcaneCareers folder. After that it opens on the
[Home](#home). To change your answers later, click **Change what I look for** there.

Each step has one button that moves you on: **Continue**. Nothing is saved until the last step, and your previous
settings are copied to the `backups` folder first. If you close the window with changes that aren't saved, it asks
whether to save them. Click a step in the list on the left to go straight back to it.

## 1. Role

Choose a **family** on the left, then a **role** on the right: for example *Data analytics and business intelligence*,
then *Data analyst*. There are 83 roles in 20 families, at least two in each, and *Custom / Start from scratch* at the bottom for empty lists.
The box underneath describes the role and shows a few of its job titles.

A role fills in your job titles, level words, skills and the words that hide a job. Choosing a different role later
replaces all of those together; your countries and pay stay. On a return visit, **Keep my current settings** is chosen
and your saved role is highlighted.

A job profile has one role. To look for two kinds of work, such as admin jobs *and* data analyst jobs, finish and save
the first, then add a second [job profile](#job-profiles) from Home.

![Choosing a role](images/setup-role.png)

## 2. Job Match

Your role's lists appear as **chips**, in alphabetical order. A chip that is on is used and shows **×**. Click it to
turn it off: it turns grey, shows **+**, and isn't used, but it stays in the list. Click it again to turn it back on,
so nothing is lost by accident. **Select all** and **Deselect all** turn a whole list on or off. Type or paste additional
items in the text box below each list, one per line or separated by commas, then click **Add**.

| List | What it does |
|---|---|
| Job titles to look for | A job whose title contains one of these is a full title match. A short set is shown; **Show all** shows the rest. Big employers' job sites (Workday and Oracle) are searched with each title, so each title over 5 adds to the check time |
| Key skills | A job whose description mentions these ranks higher. Key skills count twice as much as nice-to-have skills |
| Nice-to-have skills | These also raise a job's rank, a little less than key skills |
| Hide a job that says | A job whose title has one of these words is left out of the job list |
| Minimum yearly pay in USD | 0 means ignore pay. A posting that shows a US salary below this ranks lower: 10 is taken off its score of 100. It is not removed from the job list |

**Adjust level and skill weighting** opens the finer settings: *Job Title Words* (a job gets part of the title score when
its title has both one of these and one of the *Job levels you want*), the level lists (*Job levels you want
(Responsibility level)*, *Job Levels that are Acceptable* and *Stretch Job Levels*), phrases in a description that lower a job's score, titles to rank lower, and the points for each. See
[How a score is worked out](#how-a-score-is-worked-out).

![Job Match](images/setup-match.png)

## 3. Location

Include the countries you can work in, region by region. Jobs there get a full location match. Countries not selected
will still be included in the results with a lower ranking score. **Include every country** and **Clear all** help when
you can work almost anywhere; **Include this region** and **Clear this region** do the same for one region.

- **Include remote jobs that require one of these countries:** the posting says remote and names a country you included.
- **Include jobs with no country limit:** the posting says worldwide, anywhere, or doesn't name a country.

Include at least one country, or keep the second box on. **Show more location options** opens the rest: countries to
leave out (countries selected there are explicitly excluded from the results), places you cannot live or work, countries to rank higher (for example Portugal +8), other place words such
as a city, and the words that mean no country limit. Hong Kong SAR and Macao SAR are listed separately from China:
leave them out too if you don't want jobs there.

![Location](images/setup-where.png)

## 4. Scheduling

- **Check companies now** saves and starts the first check. It reads the companies that suit your role's family first,
  then that day's share of the rest.
- **Finish without checking** saves and opens Home.
- **Check automatically** sets an automatic check on the days you choose, at the time you choose (24-hour time). All
  seven days are chosen to start with, at 04:00, so the check is done before you sit down. For a check two or three
  times a week, choose just those days, such as Mon, Wed and Fri. On a schedule that skips days, each check also reads
  the companies set for the days skipped before it (Wednesday also reads Tuesday's), so every company is still covered.

The first time, your company list is made from the included list of company career pages. The job list is saved in
your DarcaneCareers folder; **Choose another folder** puts it in OneDrive, Google Drive or iCloud so you can read it on
your phone. If a one-time download is needed to read some career pages, a **Download now** button appears here.

A check reads company career pages and can take a few hours. You can keep using the computer, or close the window: the
check keeps going. **Close the job list in Excel before it finishes**, or that day's rows can't be saved.

![Scheduling](images/setup-start.png)

If you already have jobs, change your settings and click **Finish without checking**, it asks when to update their
scores. The changes will be reflected in the **Score** column of your results.

- **Yes, update the scores in my existing results** updates them now. Close the job list in Excel first.
- **No: Update the scores during my next scheduled run** (or *next check*, if there is no schedule) leaves it to the
  next check, which notices the changed settings and updates every score.

**Check companies now** doesn't ask: that check updates the scores itself.

## Setup without a window

On a computer with no screen (for example a Linux server), or with `darcane setup --text`, Setup asks the same
questions in the terminal instead. Each question shows what you have now: press Enter to keep it. In lists, type items
separated by commas to add them; type `-2,5` to remove items 2 and 5, or `-2-5` to remove items 2 to 5.

# Using DArcane Careers day to day

## Home

This is what DArcane Careers opens on after the first setup.

- **Last check finished** shows the weekday, date and time, or *No check has run yet*.
- **Jobs marked New** counts the rows in your job list whose Status is still New; **Strong matches** counts the
  Strong ones among them. The table shows up to 50 of them, best first: Match, Title, Company and Status. Scroll it with
  the mouse wheel or the scroll bar, or press and drag the list. Drag the line under it to make it taller or shorter.
  Double-click a job to open the posting. Open the job list for all your jobs.
- *Be sure to check your Company List and update it if necessary:* the note above the buttons is a reminder that the
  companies you check decide which jobs you see.
- While a check is running, it says so, and the counts wait until the check has finished.
- If the last check was two or more days ago, or didn't finish, a banner says so.

| Button | What it does |
|---|---|
| **Open job list** | Opens `jobs.xlsx` |
| **Check again** | Checks that day's share of your companies now |
| **Change what I look for** | Opens the four setup steps on your saved role |

On the left, **Company List** opens the tools for your list of companies, **Help** explains checks in short,
and **About** shows the version, the license and credits. **Close**, at the bottom right of these screens, closes
DArcane Careers.

## Job profiles

A job profile is one search: a role, its job match, location and schedule, and its own job list. Most people need one.
To look for two kinds of work at once, such as admin jobs and data analyst jobs:

1. Finish and save your first job profile.
2. On Home, click **Add a job profile** and type a name, for example *Data analyst*.
3. Go through the four steps for it. It starts fresh, with no role chosen from your first profile.
4. Pick a job profile in the **Job profile** list on Home to see its jobs, check it, or change it.

Each job profile has its own job list, named after it (`jobs - Data analyst.xlsx`), so you can open two in Excel side by
side. All job profiles share one Company List. Each one checks the companies on its own, so two job profiles take about
twice as long: give them different times in Scheduling. The first job profile stays in your DarcaneCareers folder; the
others are in its `profiles` folder, one folder each.

![Home](images/daily-home.png)

## Running it

- **Automatically:** if you switched on the daily run, DArcane Careers runs at your chosen time. On Windows it catches up
  when your PC was asleep or off at that time.
- **By hand:** **DArcane Careers Run now** in the Start menu (Windows), Applications → DArcane Careers (Mac), your applications menu (Linux),
  or `darcane run` in a terminal.

On Windows, DArcane Careers stops the PC from going to sleep while a run is in progress, then lets it sleep again.

A full run takes **several hours**, mostly because Workday sites limit how fast they answer and DArcane Careers waits
politely between retries. With the original 177 sites it took 3 to 5 hours; the starter list now has 307, so expect longer.
Ways to shorten it:

- **Day column:** in sites.xlsx, give sites a Day (for example `Mon` or `Weekdays`) so each is checked only on those days.
  The daily run follows it. A blank Day means every day.
- **Quiet sites:** a site that has had no job matching your settings for 90 days is checked once a week instead of daily.
  As soon as it has a match again, it goes back to daily. This starts once your sites list is 90 days old; the names are
  in `logs/quiet_sites.txt`. `darcane run --include-quiet` checks them anyway.
- **Part of the list:** `darcane run --batch 40` checks the 40 sites checked longest ago; `--group Finance` checks one group.

While it runs you'll see one line per site: `ok` with the number of jobs, or `FAIL` with the reason.
A site may answer `HTTP 429`, which means "slow down". That's normal: it is checked again on the next run.

**Changed a site's address or removed a row?** At the start of each run, jobs from addresses that are no longer
anywhere in sites.xlsx are closed, so they don't linger in your tracker. Switching a row off (Enabled = N) keeps its jobs.

**Close jobs.xlsx in Excel before a run.** If it's open, DArcane Careers can't update it and saves that run's results to
`jobs_latest.xlsx` next to it instead.

## Reading your tracker

Open **jobs.xlsx** in your DarcaneCareers folder (or the folder you chose in Setup). The best matches are at the top.

![The jobs.xlsx tracker](images/tracker.png)

| Column | Meaning |
|---|---|
| Score | 0–100. How well the job matches your settings |
| Status | Your progress. Pick from the list: New, Interested, Applied, Phone Screen, Interview, Offer, Rejected, Withdrawn, Not a fit |
| Company, Title | From the posting |
| Region, Country, State, City | Where the job is, worked out from the posting's location. State is the state, province or county, written out in full (e.g. *Texas*, *Ontario*, *New South Wales*); it is blank when the location doesn't say. Region is one of North America, Latin America, European Union, Europe (non-EU), Middle East, Africa, South & Central Asia, Southeast Asia, East Asia or Oceania. When a posting names only a broad area, Region shows it, e.g. *Europe, Middle East & Africa* or *Asia-Pacific*. *Multiple* means several places |
| Remote | Y when the posting says it's remote |
| Degree | Whether the posting asks for a degree. **Required**: a degree is required, with no alternative. **Degree/Experience**: a degree is asked for, but equivalent experience can replace it. **Preferred**: a degree is preferred, recommended or "a plus". **Blank**: the posting doesn't mention a degree, or says none is required. Degree is read from the posting's text, so blank means the posting does not say. When a posting mentions degrees more than once, the strongest wording wins |
| Flags | Notes from the scoring. See the table below |
| Link | Opens the job posting |
| Posted, First Seen | When the job was posted (if the site says) and when DArcane Careers first saw it |
| Applied Date, Follow-up, Contact, Notes | Yours to fill in. Applied Date fills itself in the first time Status shows you applied |
| Job ID | The app's reference for the job. Don't change it |

Three more columns are hidden: **Location (raw)** as the site wrote it, **Why Scored** (how the score was made up and which
of your skills were found) and **AI Note** (not used by this version). Right-click the column letters and choose **Unhide** to see them.

**Your typing is safe.** Status, Applied Date, Follow-up, Contact and Notes are read back before every run and kept.
Jobs you have worked on stay in the tracker even after the posting closes. Change the other columns as much as you like,
but DArcane Careers rewrites them on each run.

**Flags**

| Flag | Meaning |
|---|---|
| Region-restricted | A remote job limited to a region you said you can't work from |
| Location mismatch | An on-site job somewhere not in your places or favored countries |
| Location unknown | The posting gave no location DArcane Careers could read |
| Excluded country | Located only in a country you chose to leave out (these usually stay out of the tracker) |
| Preferred country | In a country you gave bonus points |
| Remote bonus | A remote job, open outside a single region, that earned your remote bonus |
| Excluded title | The title contains one of your *rule out* words |
| Avoid-term in description | The description contains a phrase that costs points |
| Below salary floor | The stated salary is under your minimum |
| Title-only score | The site gave no description, so only the title was scored |

## Managing your sites list

Your list is **sites.xlsx** in your DarcaneCareers folder. Change it from **Company List** on Home, or in Excel.

**Add a company:** in **Company List** (from Home), paste the address of the page that **lists** the jobs under *Add a company*,
check the company name, then click **Check and add**. DArcane Careers checks which hiring platform the site uses and adds it.

**Edit in Excel from the Company List:** click **Open in Excel**, make your changes, save the file and close Excel,
then click **Check the list**.

**Start over:** click **Start over with a new list...**, then choose the included list or an empty one. Your current list
is copied to the `backups` folder first.

**More:** **Check everything now** reads every company now, not just that day's. **Balance the week** spreads your
companies evenly over the days of the week. **Switch on companies for** your role's family switches on the included
companies tagged for it. Close Excel before using the last two.

![The company list](images/company-list.png)

**Edit in Excel:** the shared list has a tab per group of sites, such as *Healthcare & Pharma* or *Energy & Utilities*.
Columns:

| Column | What to put |
|---|---|
| Enabled | `Y` to check the site, `N` to skip it |
| Company | Any name you like |
| URL | The page that lists the jobs |
| Type | Usually `Auto`. See below |
| Notes | Anything. DArcane Careers ignores it |
| Group | Optional label, such as Finance. `darcane run --group Finance` checks only that group |
| Day | Optional: which days to check the site. `Daily` or blank, `Mon` ... `Sun`, `Weekdays`, or several such as `Mon, Thu` |

If you set up the daily run before version 0.3.0, open **Change what I look for** and click **Finish without checking**
once, so the daily run starts following the Day column.

| Type | Use for |
|---|---|
| Auto | Almost everything. DArcane Careers works out the platform |
| greenhouse, lever, ashby, workday, smartrecruiters, workable, recruitee | Force a common hiring platform, if Auto picks the wrong one |
| oracle_hcm, eightfold, sf_rmk | Oracle Cloud HCM, Eightfold and SAP SuccessFactors career sites, which Auto can't always recognize |
| phenom, radancy | Phenom and Radancy (TalentBrew) career sites, used by many large employers. Auto recognizes them from the page |
| adecco | Adecco's country job sites (35 countries supported) |
| jsonapi | Sites that load their jobs from a simple data feed (see the note below the table) |
| generic | An ordinary careers page that isn't on a known platform |
| playwright | Sites that show no jobs until JavaScript runs. Needs the browser engine |
| icims | iCIMS career sites. In testing they refused automated reads, so keep these switched off (Enabled = N) |

For a jsonapi feed that needs a POST request, write the URL like this, with the request body after the `|`:
`POST https://host/api?page={page} | {"json": "body"}`

**Adecco sites in other languages:** Adecco sites in Italy, Germany, France, Spain, Belgium and the Netherlands list many
jobs, but few reach your tracker, because their titles are in the local language and your title rules are in English.
Add local-language titles in **Change what I look for** if you want those jobs.

**A site returns no jobs?** Run `darcane diagnose <url>`. It explains what it found and suggests a fix, such as the
right Type. `darcane check` does the same for every site at once and writes `site_check.xlsx`.

After editing, click **Check the list** in **Company List** to catch typos and duplicates.

## Your tracker on your phone

DArcane Careers can't run on a phone, but your tracker can sync to one:

1. In Setup, under *Where your tracker is saved*, choose a OneDrive, Google Drive or iCloud folder.
2. Open jobs.xlsx in the Excel app on your phone. You can read jobs and update Status and Notes.

- **Don't edit on your phone while a run is in progress.** The sync can create a conflicting copy.
- **Keep your DarcaneCareers folder itself out of synced folders.** Syncing can damage the database (`jobhunt.db`).
  Only the tracker should move.

## Updating

Run the installer for the new version. Your files are kept.

- **Windows setup program:** download and run the new `DArcane-Careers-Setup-<version>.exe`.
- **Script installers:** run `install.cmd` or `install.sh` again. Without a downloaded copy, they fetch the newest release.

## Uninstalling

- **Windows:** Start menu → DArcane Careers → **Uninstall DArcane Careers**, or Settings → Apps.
- **macOS and Linux:** run `sh "<program folder>/uninstall.sh"` (folders are listed in [Where everything is](#where-everything-is)).

Uninstalling removes the program, its shortcuts and the daily run. At the end it asks whether to **also delete your
DarcaneCareers folder** (settings, company list and job list). **No** is the default, so a later install picks up
where you left off. Choose **Yes** for a fresh start: the next install then opens the four setup steps again.
If you set `DARCANE_HOME`, that folder is never deleted for you.

The browser engine, if you downloaded it, is kept too, because other programs can share it. To free its 150 MB, delete the
`ms-playwright` folder: `%LOCALAPPDATA%\ms-playwright` on Windows, `~/Library/Caches/ms-playwright` on macOS,
`~/.cache/ms-playwright` on Linux.

# Troubleshooting

| Problem | What to do |
|---|---|
| **Windows protected your PC** | SmartScreen warns about any unsigned program. **More info → Run anyway**. See [Windows setup program](#windows-setup-program). |
| **Windows Security says a threat was found** in DArcane Careers | Packaged Python apps are sometimes wrongly flagged. Don't turn off your antivirus. Check the file's checksum against `SHA256SUMS.txt`, report it in a GitHub issue, and use the script installer meanwhile. |
| **Blocked by your organization / administrator** | Company policy. Use the [script installer](#windows-script-installer) or ask IT. |
| **"The sites list is open in Excel"** | Close sites.xlsx in Excel and try again. |
| **Results went to jobs_latest.xlsx** | jobs.xlsx was open during the run. Close Excel. The next run writes to jobs.xlsx again. |
| **A site shows FAIL in every run** | Open the URL in your browser. If the jobs page moved, update the URL. If jobs only appear after the page loads, set Type to `playwright`. |
| **A site says it was rate-limited (429)** | The site asked DArcane Careers to slow down. It retries more slowly next run. Nothing to do unless it continues for days. |
| **Too many jobs I don't want** | Add words to *rule out* in Setup, or raise `min_score_export` in profile.yaml. |
| **Jobs I expected are missing** | Check the company is in your sites list and enabled; add titles or title words in Setup; for Workday sites, add search terms. |
| **The daily run didn't happen** | Windows: the PC must be on, or it runs as soon as you start it. Mac: it must be awake at that time. Check `logs/scheduled.log`. Home shows when the last check finished. |
| **"No profile found"** | Open DArcane Careers and finish the four setup steps first. |
| **A new install opens Home, not the setup** | Your DarcaneCareers folder from an earlier install is still there, so your old settings were kept. Click **Change what I look for**, or uninstall and choose to delete your files for a fresh start. |
| **Setup asks questions in a terminal instead of opening a window** | Your Python has no Tk. Windows: reinstall Python from python.org with *tcl/tk and IDLE* ticked. Mac (Homebrew): `brew install python-tk`. Ubuntu or Debian: `sudo apt install python3-tk`. Then run the installer again. |
| **Setup shows "Something went wrong"** | The details are in `logs/setup-errors.log`. Please include them in a GitHub issue. |
| **Browser-type sites fail on Linux** | Install the browser's system libraries; see [Linux](#linux). |
| **A site fails with "Executable doesn't exist"** | The browser engine isn't downloaded. Open **Change what I look for**, go to step 4 and click **Download now**, or run `darcane browser-install`. (Before 0.2.2, the Windows setup program looked in the wrong folder even after the download.) |

If you're still stuck, open an issue on GitHub (see [Getting help](#getting-help)) and include the last lines of `logs/jobhunt.log`.
Remove anything personal first.

# Reference for advanced users

## Where everything is

| | Windows | macOS | Linux |
|---|---|---|---|
| **Your files** | `%USERPROFILE%\DarcaneCareers` | `~/DarcaneCareers` | `~/DarcaneCareers` |
| Program (setup program) | `%LOCALAPPDATA%\Programs\DArcane Careers` | n/a | n/a |
| Program (script installer) | `%LOCALAPPDATA%\DarcaneCareers` | `~/Library/Application Support/DarcaneCareers` | `~/.local/share/darcane-careers` |
| Command | Start menu items | `~/.local/bin/darcane` | `~/.local/bin/darcane` |

Set the environment variable **DARCANE_HOME** to keep your files somewhere else, or use `--profile <path>` on any command;
data files are read from the folder that holds the profile.

**Your DarcaneCareers folder**

| File or folder | What it is | Safe to edit? |
|---|---|---|
| `profile.yaml` | Your settings | Yes. Setup is easier |
| `sites.xlsx` | Career sites to check | Yes, in Excel |
| `jobs.xlsx` | Your tracker | Yes: the tracking columns are kept |
| `jobs_latest.xlsx` | Results of a run made while jobs.xlsx was open in Excel | Yes. Delete it once you've seen it |
| `jobhunt.db` | SQLite database of every job and site seen | No. Delete it to start over (you lose tracking not in jobs.xlsx) |
| `backups/` | Earlier versions of profile.yaml (made by Setup) and of jobs.xlsx (the last 14, made before each run) | Yes |
| `logs/jobhunt.log` | Detailed log of every run | Read only |
| `logs/scheduled.log` | Output of the daily run | Read only |
| `logs/quiet_sites.txt` | Sites skipped as quiet on the last run | Read only |
| `logs/setup.log`, `logs/setup-errors.log` | Messages and errors from the Setup window | Read only |
| `run_darcane.cmd` / `.sh` | Started by the daily run | Recreated by Setup |

## Commands

Run `darcane --help` or `darcane <command> --help` for the full list.

| Command | Options |
|---|---|
| `darcane setup [--text]` | The default when no command is given. Opens the Setup window; `--text` asks the questions in the terminal instead |
| `darcane run` | `--batch N`: check only N sites, oldest first. `--all`: every site. `--only TEXT`: sites whose name or URL contains TEXT. `--group NAME`: one Group. `--today`: only sites whose Day includes today (the daily run uses this). `--day Mon`: as `--today` for another day. `--include-quiet`: also check quiet sites. `--redetect`: re-check each site's platform. `--rescore`: also re-rank stored jobs |
| `darcane rescore` | Re-rank stored jobs after changing settings. No internet. (A run also re-ranks everything by itself when your scoring settings have changed) |
| `darcane check [--only TEXT] [--browser]` | Test every site without saving anything; writes `site_check.xlsx` with suggested fixes |
| `darcane diagnose <url> [--browser]` | Explain why one URL does or doesn't work |
| `darcane discover [--only TEXT] [--all]` | For sites returning nothing, open them in the browser engine and report which hiring platform they use. Writes `discovery.xlsx` |
| `darcane tracker` | Open your job tracker, `jobs.xlsx` (what the **DArcane Careers jobs** shortcuts run) |
| `darcane dump` | Write every job in the database to `jobs_all.xlsx`, including low scores |
| `darcane sites add <url> [--company NAME]` | Add a site, detecting its platform |
| `darcane sites check` | List problems. Exit code 1 if any |
| `darcane sites open` | Open sites.xlsx |
| `darcane sites export [file.csv]` | Write the list as CSV, in the format of the shared list |
| `darcane schedule [status \| on HH:MM \| off]` | The daily run |
| `darcane browser-install` | Download the browser engine |
| `darcane init` | Create an empty sites.xlsx template |

Global options: `--profile <path>`, `--pause` (wait for Enter before closing), `--version`.

**On Windows with the setup program** there is no `darcane` command: use the program's full path instead.
The quotes are needed because the folder name has a space in it. In PowerShell:

```powershell
& "$env:LOCALAPPDATA\Programs\DArcane Careers\DarcaneCareers.exe" rescore
```

In Command Prompt:

```bat
"%LOCALAPPDATA%\Programs\DArcane Careers\DarcaneCareers.exe" rescore
```

## profile.yaml

Every key, matched case-insensitively. Lists can be written `[a, b]` or one `- item` per line.

| Key | Default | Meaning |
|---|---|---|
| `files.sites_file` | sites.xlsx | Sites list. Relative to the DarcaneCareers folder, or a full path |
| `files.output_file` | jobs.xlsx | The tracker. Can be a full path, e.g. in OneDrive |
| `files.db_file` | jobhunt.db | Database. Keep it out of synced folders |
| `run.batch_size` | 0 | Sites per run; 0 = all. With e.g. 120, runs rotate through the list |
| `run.threads` | 8 | Sites checked at once. Requests to the same site are still spaced out |
| `run.per_host_delay_sec` | 0.7 | Pause between requests to one site. Please don't lower it |
| `run.min_score_export` | 35 | Jobs scoring below this stay out of the tracker |
| `run.detail_fetch_min_title_score` | 0.30 | Full descriptions are only downloaded for titles at least this plausible (0–1) |
| `run.generic_max_links` | 40 | Job links followed on an ordinary careers page |
| `run.max_jobs_per_site` | 3000 | Safety limit per site |
| `run.stale_after_days` | 0 | 0 keeps closed jobs you have worked on; others leave the tracker |
| `run.quiet_after_days` | 90 | A site with no matching job for this many days becomes a quiet site |
| `run.quiet_check_days` | 7 | Quiet sites are checked every this many days |
| `target_titles` | | Full titles you want |
| `title_keywords` | | Words giving partial title credit |
| `seniority_preferred` / `_acceptable` / `_stretch` | | Level words, best to least |
| `avoid_title_terms` | intern, ... | Titles containing these are dropped |
| `lower_priority_title_terms` | | Titles you want to see but rank lower: they stay, lose points and are flagged Lower priority |
| `lower_priority_points` | 15 | Points taken off those titles |
| `keywords_must` / `keywords_nice` | | Skills in title and description, weight 2 / 1 |
| `keyword_saturation` | 8 | Weighted hits that earn the full keyword score |
| `avoid_description_terms` | | −10 points each when found |
| `accept_remote` | true | Remote jobs count as a location match |
| `locations_ok` | remote, worldwide, anywhere | On-site locations that suit you |
| `restricted_regions` | | Remote jobs limited to only these get the Region-restricted flag |
| `unrestricted_hints` | worldwide, ... | Words showing a remote job is open everywhere |
| `countries_favored` / `countries_excluded` | | Countries to favor, or to drop on-site jobs from. Any case; UK, USA, UAE, Holland, Czech Republic and Korea also work. An unrecognised name prints a WARNING during a run; Setup checks names for you |
| `country_bonus` | {} | Extra points per country, e.g. `{portugal: 8}` |
| `remote_bonus` | 0 | Extra points for fully remote jobs; not added on top of a country bonus |
| `min_salary_usd` | 0 | Salary floor; 0 = ignore |
| `weights.title` / `.keywords` / `.seniority` / `.location` / `.semantic` | 35 / 30 / 10 / 15 / 10 | How much each part counts. Relative; needn't add to 100 |
| `use_embeddings` | false | Optional local meaning-based matching. Needs `sentence-transformers` (about 500 MB) |
| `profile_text` | | A short summary of you, used only with embeddings |
| `workday_search_terms` | | Searches run on each Workday and Oracle Cloud HCM site |
| `it_audit_contributor` | false | Audit titles are dropped unless this is true; then IT/cyber audit roles below manager level are kept |

## How a score is worked out

Each job gets four part-scores from 0 to 1: **title** (closeness to your titles, partial credit for title words),
**keywords** (weighted skills found, capped at `keyword_saturation`), **seniority** (preferred, acceptable or stretch level
words) and **location** (remote, places, countries). They are combined with your `weights` into 0–100. Then:

- a title containing a *rule out* word is capped at 10;
- each *costs points* phrase takes 10 off;
- a stated salary below your floor takes points off;
- country and remote bonuses are added;
- the result is kept between 0 and 100.

The **Why Scored** column shows the part-scores and the skills found. Scoring runs entirely on your computer and gives
the same result every time.

## jobs.xlsx columns

Score, Status, Company, Title, Region, Country, State, City, Remote, Degree, Flags, Link, Posted, First Seen, Applied Date,
Follow-up, Contact, Notes, Job ID, then hidden: Location (raw), Why Scored, AI Note. The tracking columns (Status, Applied Date, Follow-up, Contact, Notes)
are matched to jobs by **Job ID**, so don't change that column. A copy of jobs.xlsx goes to `backups/` before each rewrite.

## jobhunt.db

A SQLite database you can open with any SQLite tool (read-only is safest).

| Table | Holds |
|---|---|
| `jobs` | One row per job: where it came from, title, location, description, score and flags, open or closed, and your tracking fields |
| `sites` | One row per site: platform found, last checked, last result, failures in a row, last error |
| `runs` | One row per run: start, finish, sites checked and failed, jobs listed, new and closed |
| `skipped` | Jobs whose titles clearly don't fit, so their details aren't downloaded again for a while |

## The daily run

- **Windows:** a Task Scheduler task named **DarcaneCareers**, for your user only. It runs daily at your time, catches up after
  sleep or shutdown, runs on battery, and waits for a network. It starts `run_darcane.cmd`, which logs to `logs/scheduled.log`.
- **macOS and Linux:** one line in your crontab ending `# darcane-careers`, starting `run_darcane.sh`.

Change it in Setup or with `darcane schedule`. Uninstalling removes it.

# Getting help

- **Questions and ideas:** the project's **Discussions** tab on GitHub.
- **Something broken:** open an **issue** on GitHub. The form asks for what's needed.
- **Security problems:** report them privately; see `SECURITY.md` on GitHub.

Support is given in spare time, through GitHub only. DArcane Careers is provided under the GNU GPL v3, **without any warranty**.

## Credits

This product includes information from the O*NET Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license. O*NET is a trademark of USDOL/ETA. DArcane Careers has modified this information. USDOL/ETA has not approved, endorsed, or tested these modifications.
