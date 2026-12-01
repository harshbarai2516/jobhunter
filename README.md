# Job-hunt kit

Three résumés + a semi-automatic job pipeline + a 10-day plan. **Start with `PLAYBOOK.md`.**

```
facts.yaml                     <- edit this ONE file: your details, education, experience
resumes/build_resumes.py       <- builds the 3 résumés (.docx) from facts.yaml
resumes/*.docx                 <- Backend / Full-Stack / Data Analyst-Scientist
pipeline/jobhunt.py            <- the CLI. Run it with no command for the menu
pipeline/config.yaml           <- what you want: locations, seniority limit, keywords per track
pipeline/companies.yaml        <- startups to watch (Greenhouse / Lever / Ashby slugs)
pipeline/ats.py                <- our ATS checker (résumé vs a posting)
pipeline/tailor.py             <- reshapes your résumé for one posting, honestly
pipeline/apply_kit.py          <- cover letters + answer bank
answers.yaml                   <- your ready answers to common application questions
pipeline/learn_pandas.py       <- guided pandas tour on your job data
HOW_IT_WORKS.md                <- architecture and how to customise
LEARN_PANDAS.md                <- pandas basics with exercises
pipeline/ai.py                 <- optional AI fit review + drafts (needs ANTHROPIC_API_KEY)
pipeline/tests/                <- offline tests
PLAYBOOK.md                    <- the plan: what to do each day, templates, interview prep
```

## Quick start

```bash
pip install -r pipeline/requirements.txt
# 1. fill facts.yaml, then:
python resumes/build_resumes.py             # open the .docx files, clear every yellow [[...]]
# 2. every morning:
python pipeline/jobhunt.py fetch
python pipeline/jobhunt.py queue --top 20   # add --ai after: export ANTHROPIC_API_KEY=...
# 2b. for one job:  ats 12 | tailor 12 | kit 12 | ask "question"   (see HOW_IT_WORKS.md)
# 3. after you send an application:
python pipeline/jobhunt.py mark <id> applied
```

## What it does and does not do

- Pulls jobs only from sources meant for programs: Remotive, RemoteOK, Arbeitnow, the Hacker News
  "Who is hiring?" thread, and company boards on Greenhouse, Lever and Ashby. It does **not** scrape
  LinkedIn, Indeed, Naukri or Glassdoor (their terms forbid it and accounts get banned), and it
  does **not** auto-submit applications. You read every draft and press send.
- Scores jobs against your three tracks, drops "US only" roles, and penalises postings that ask for
  more experience than you have.
- Drafts honest outreach from `facts.yaml` only. With an API key, Claude also reviews fit and
  names your gaps. It is told never to invent experience.
- Tracks every application in `out/jobs.db` (SQLite) and tells you when to follow up.

## Status of testing

- 23 offline tests pass (`python -m unittest discover -s pipeline/tests -v`): parsers against sample
  responses, scoring, filtering, de-duplication, the queue, and status tracking.
- **The live APIs were not reachable from the environment this was built in**, so the very first
  `fetch` on your machine is the real test. Each source is isolated: if one has changed format,
  `fetch` prints `skipped (...)` for it and carries on with the rest. Send me that line and the
  fix is a few lines in `pipeline/sources.py`.
- Please keep the request rate gentle (the code already waits between calls) and keep the
  source link on jobs you use from RemoteOK and Remotive, as their terms ask.
