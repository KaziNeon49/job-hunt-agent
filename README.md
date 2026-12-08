# 🎯 Job Hunt Agent

An agent that reads your CV, finds **remote jobs in any field (data, design, marketing, software, support, accounting…) that you are actually allowed to apply for**, scores how well you fit each one, tells you which skills you are missing, and drafts a cover letter, **using only facts from your own CV**.

It is **free**: no paid AI API and no account.

**▶ Try it live: https://kazi-job-hunt-agent.netlify.app**
(The first load takes 20–40 s, because the whole Python app runs inside your browser, so your CV never leaves your computer. Tick "Try with a sample CV" if you have none at hand.)

## What it does

1. **Reads your CV** (PDF, DOCX or TXT): skills, skills marked "(learning)", project/experience sentences, links.
   - **Works out which jobs suit you** (`agent/roles.py`): titles named in the CV headline plus job families whose key skills you have (e.g. Photoshop + Illustrator → graphic designer). You can edit the list.
2. **Finds jobs** from four free public job APIs: [Himalayas](https://himalayas.app), [Jobicy](https://jobicy.com), [Remote OK](https://remoteok.com), [Remotive](https://remotive.com).
   - You type any job titles; it keeps jobs whose title fits them and removes duplicates.
   - **Checks location rules**: a job limited to "USA only" is hidden if you live in Bangladesh.
3. **Scores each job, 0–100**:

   | Part | Weight | How |
   |---|---|---|
   | Skills covered | 40% | skills the job names that your CV also names (≈75 skills across data, design, marketing, software, finance and support, with aliases, e.g. *PostgreSQL → SQL*). Soft skills count half, "learning" skills count half, and jobs that name only 1–2 skills can't reach a high score |
   | Wording similarity | 35% | TF-IDF cosine between your CV and the job post |
   | Level fit | 25% | entry/junior roles score high; senior roles and "5+ years" posts score low |

4. **Learn next**: the skills your best-fit jobs ask for most that your CV lacks.
5. **Drafts a cover letter** (editable, download as .docx/.txt):
   - picks the 3 CV sentences closest to the job post;
   - names the skills the job asks for that you have;
   - states missing skills honestly instead of claiming them.
6. **Bangladesh circulars**: for every job title that fits your CV, one-click searches on LinkedIn (Bangladesh), Google Jobs, skill.jobs and bdjobs.
   - These sites don't allow other apps to copy their circulars, so the agent links to them instead of scraping.
7. **Check a circular + deadline**: paste any circular (bdjobs, LinkedIn, Facebook, a newspaper).
   - You get the match score and a cover letter.
   - The **deadline is read from the text** (English or Bangla, e.g. "আবেদনের শেষ তারিখ: ০৬ জানুয়ারি ২০২৭"), with a days-left countdown.
   - Checked circulars are listed by nearest deadline and can be downloaded as CSV.

## Run it

```powershell
pip install -r requirements.txt
streamlit run app.py
```

Put your CV in this folder as `my_cv.docx` or `my_cv.pdf` (it is git-ignored), or upload it in the app.

**Daily report without the app**: writes `reports/<date>/jobs.md`, `jobs.csv` and one cover letter per top job, and marks jobs that are new since the last run:

```powershell
python run_agent.py --top 10 --min-score 50
```

You can schedule it with Windows Task Scheduler for a fresh list every morning.

## Website (Netlify, no server)

Live: **https://kazi-job-hunt-agent.netlify.app**

`site/` is a hand-built static site (HTML, CSS, plain JavaScript, no framework). It loads in about two seconds and does everything in the visitor's browser, so the CV never leaves their device.

- `site/js/engine.js`: the same CV reading, role suggestion, TF-IDF scoring, level check, deadline reader and cover letter as the Python package, ported to JavaScript.
- `site/js/sources.js`: the four job APIs with a 6-hour cache in `localStorage`. Himalayas gives each job's closing date, shown as a deadline on the card.
- `site/js/app.js`: the page: upload (PDF via pdf.js, DOCX via mammoth), job cards, cover letter drawer, Bangladeshi circular search links, paste-a-circular check and a saved list with CSV export.
- Each job card shows a short description (click to expand), plus "Also on LinkedIn · bdjobs" links. bdjobs puts no search terms in its URL, so the bdjobs link is a Google search of bdjobs circulars from the last 30 days.
- **Deadline reminders:** the bell on a card saves the job to *My list* and offers a calendar file (`.ics`, with alerts 3 days and 1 day before; works on phones, Outlook and Apple Calendar even when the site is closed), a Google Calendar link, or browser notifications. When a saved deadline is 3 days away or closer, a banner (and a notification, if turned on) appears when the site is opened. Everything is kept in the visitor's browser; there is no server or email.
- `build_site.py` regenerates `site/js/data.js` from `agent/skills.py` and `agent/roles.py`, so the skill list has one source.

Himalayas does not allow requests from browsers, so `site/_redirects` makes Netlify proxy `/proxy/<site>/...` to all four APIs. `serve_site.py` does the same locally:

```powershell
python build_site.py
python serve_site.py          # http://localhost:8503
netlify deploy --prod --no-build --dir site
```

## Project layout

```
agent/skills.py    skill dictionary + finder
agent/cv.py        CV reader/parser
agent/sources.py   job APIs, 6-hour disk cache
agent/match.py     scoring, level check, location check, skill gaps
agent/letter.py    cover letter drafting + .docx export
app.py             Streamlit app
run_agent.py       command-line daily report
site/              the website (HTML/CSS/JS)
build_site.py      exports skills + roles to site/js/data.js
serve_site.py      local server for site/ with the API proxy
agent/roles.py     suggests job titles from the CV
agent/deadline.py  reads the deadline from a circular (English + Bangla)
```

## Being a good API citizen

The job APIs are free, and they ask users to credit them and not over-fetch. So this agent:
- caches results for 6 hours;
- shows the source of every job;
- sends you to the original job page to apply.

Job data belongs to those sites and the employers.

## Limits

- Matching is keyword + TF-IDF based, not a language model, so read every letter and edit it before you send it.
- Free APIs mostly list **remote** jobs. For local Bangladeshi jobs, use the *Bangladesh circulars* links and the *Check a circular* tab.
