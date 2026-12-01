# How the kit works (and how to bend it to your needs)

## The idea
You can build end-to-end projects, so the kit helps you **apply faster and more precisely**, never by faking anything. It finds jobs, scores them against you, shapes your résumé for each one, drafts the paperwork, and tracks the result. **You** read, check and press send.

## Data flow
```
facts.yaml ─┬─> resumes/build_resumes.py ─> 3 base résumés (.docx)
            │
open job APIs ─> sources.py ─> jobs.db (SQLite) ─> scoring (config.yaml) ─> queue / rank
                                             │
                      one job (id or pasted JD)
                           ├─ ats      ─> score 0-100 + missing keywords
                           ├─ tailor   ─> résumé reshaped for that job (.docx)
                           ├─ kit      ─> tailored résumé + cover letter + answers
                           └─ ask      ─> best answer to any form question
answers.yaml ─> answers / ask / kit (your pre-written answers, placeholders filled from facts)
jobs.db ─> stats, followups, insights, export (pandas)
```

## Files
| File | Job |
|---|---|
| `facts.yaml` | **Single source of truth** about you. Everything is built from it. Fill every `[[...]]`. |
| `answers.yaml` | Your answer bank (~25 common questions). Edit the wording to sound like you. |
| `templates/` | Cover letter templates by track. |
| `resumes/build_resumes.py` | Defines the 3 tracks and writes .docx files. |
| `pipeline/config.yaml` | Tracks' keywords, locations accepted/rejected, scoring weights, skill vocabulary. |
| `pipeline/companies.yaml` | Startups whose public job boards (Greenhouse/Lever/Ashby) to watch. |
| `pipeline/sources.py` | Fetchers for each job source. |
| `pipeline/ats.py` | Our ATS checker. |
| `pipeline/tailor.py` | Résumé tailoring. |
| `pipeline/apply_kit.py`, `ai.py` | Cover letters/answers; optional Claude layer. |
| `pipeline/jobhunt.py` | The command-line front door. |

## The ATS score (0-100)
Keywords 60 (required skills weigh more than "nice to have") + title match 10 + experience-level fit 10 + format 10 (plain text, standard headings, no tables/images) + quality 10 (numbers, action verbs, no empty placeholders).
It is **our approximation** of what real systems do; real ones differ. Use it to find gaps, not as truth. Aim for 75+ **honestly**.

## Tailoring: what it will and won't do
Does: choose the best of your 3 résumés, move matching skills first, add a "Relevant to this role" line, reorder projects and bullets, add one summary sentence, trim to one page.
Won't: add any skill that isn't in your résumé or `skills_bank`. If the posting needs Docker and you really know Docker, add it to `skills_bank` in `facts.yaml`. If you don't, learn it or skip the job.

## Customising
- **Add a track** (e.g. DevOps): add an entry to `TRACKS` in `build_resumes.py`; an entry under `tracks:` in `config.yaml` (`resume`, `title_words`, `keywords: word: weight`); add the key to `TRACK_KEYS` in `tailor.py`.
- **Change scoring**: edit weights/keywords in `config.yaml`; run `rank` to re-score everything.
- **Change locations**: `accept_locations` / `reject_phrases` in `config.yaml`.
- **Watch more startups**: add `name: slug` under the right board in `companies.yaml` (slug is the part of their careers URL).
- **Add a job source**: write `def mysource(): -> list[dict]` in `sources.py` returning dicts with `title, company, location, url, description, posted, remote`, and add it to the `AGGREGATORS` dict at the bottom of `sources.py` (`"name": fn`). Run `fetch --only name` to test it alone.
- **Cover letters**: edit `templates/cover_letter_*.md`; placeholders `{company}`, `{role}`, `{hook}`, `{proof}`, `{bring}`, `{portfolio}`, `{github}`, `{name}` are filled.
- **Your voice**: each `answers.yaml` entry has `q` (the question), optional `alt` (other wordings, used by `ask` to match), and `default` or a per-track answer (`backend`/`fullstack`/`data`). Rewrite entries in your own words; the better they are, the less you edit later.
- **AI (optional)**: `export ANTHROPIC_API_KEY=...` then add `--ai` to `queue`, `tailor`, `kit`, `ask`. It is told to use only your facts. Always read the output.

## Rules I built in (keep them)
- No scraping of LinkedIn/Indeed/Naukri (against their terms, and gets accounts banned). Use them manually; paste a JD into `ats`/`tailor`.
- No auto-submitting. Mass-blast applications get ignored; 10 tailored ones beat 100 generic.
- Unknown facts are `[[yellow placeholders]]`, never guesses. Fill them or delete the line.

## Known limits
- Live job APIs weren't testable where this was built; if a source fails, `fetch` keeps going with the others and tells you. Report/fix the source in `sources.py`.
- Free APIs skew to remote/global roles. For India onsite jobs, also use LinkedIn/Naukri/Wellfound/Instahyre by hand, and use `ats`/`tailor`/`kit` on each pasted JD.
