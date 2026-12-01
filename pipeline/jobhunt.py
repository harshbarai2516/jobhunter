#!/usr/bin/env python3
"""Semi-automatic job pipeline. You stay in control of every send.

Run `python pipeline/jobhunt.py` with no command to see the menu.
Why not auto-submit? Job sites ban bots, application forms differ, and tailored,
human-sent messages get far more replies than bulk applications.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import ai  # noqa: E402
import apply_kit  # noqa: E402
import ats  # noqa: E402
import sources  # noqa: E402
import tailor as tailor_mod  # noqa: E402
from textutil import _has, required_years  # noqa: E402,F401  (re-exported: tests and users import them from here)

DB_PATH = ROOT / "out" / "jobs.db"
SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  n INTEGER PRIMARY KEY AUTOINCREMENT,
  uid TEXT UNIQUE,
  source TEXT, title TEXT, company TEXT, location TEXT, url TEXT,
  description TEXT, posted TEXT, remote INTEGER,
  first_seen TEXT,
  track TEXT, score INTEGER, matched TEXT, notes TEXT,
  status TEXT DEFAULT 'new', applied_at TEXT, followup_at TEXT, user_note TEXT
);
CREATE INDEX IF NOT EXISTS idx_jobs_score ON jobs(status, score DESC);
"""

GUIDE = """
JOB-HUNT KIT: what do you want to do?

EVERY MORNING
  fetch                 pull new jobs from open APIs and score them
  queue [--ai]          write today's apply list with drafts       -> out/queue-DATE.md

FOR ONE JOB (use the id number shown in the queue)
  ats <id>              ATS check: how well do your 3 résumés match this posting?
  tailor <id> [--ai]    your résumé reshaped for that posting (.docx) -> out/tailored/
  kit <id> [--ai]       tailored résumé + cover letter + ready answers -> out/kit-ID-company.md
  ask "question" [--job id]   best answer to any application question
  mark <id> applied     track it (also: skip, interview, offer, rejected)

ANY TIME
  answers               your whole answer bank as one copy-paste file -> out/answers.md
  followups             applied 5+ days ago with no reply
  stats                 your funnel
  insights              which skills do postings ask for most (pandas)
  export                everything to out/jobs.csv (+ .xlsx) to explore in pandas
  (learn pandas:  python pipeline/learn_pandas.py   and read LEARN_PANDAS.md)

NOT YET SET UP?  1) edit facts.yaml   2) python resumes/build_resumes.py   3) edit answers.yaml
Check an ATS score without the database:  ats --jd posting.txt --title "Backend Engineer"

Add a command name for details, e.g.:  python pipeline/jobhunt.py ats -h
"""


# ---------------------------------------------------------------- config / db
def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def today() -> str:
    return dt.date.today().isoformat()


def get_job(con, n: int) -> dict | None:
    r = con.execute("SELECT * FROM jobs WHERE n=?", (n,)).fetchone()
    return dict(r) if r else None


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "job"


# -------------------------------------------------------------------- scoring
def score_job(job: dict, cfg: dict) -> dict:
    """Scores one job against every track; returns the best track."""
    title = job["title"].lower()
    loc = job["location"].lower()
    body = job["description"].lower()
    text = f"{title}\n{body}"
    notes: list[str] = []

    # eligibility first: can you actually take this job?
    gate = f"{loc}\n{body[:1500]}"
    for phrase in cfg.get("reject_phrases", []):
        if phrase in gate:
            return {"track": "", "score": 0, "matched": [], "notes": [f"excluded: '{phrase}'"]}
    open_to_us = job.get("remote") or any(a in gate for a in cfg.get("accept_locations", []))
    penalty = 0 if open_to_us else 30
    if not open_to_us:
        notes.append("location unclear")

    years = required_years(text)
    max_years = cfg.get("experience_max_years", 3)
    if years > max_years:
        penalty += min(45, 15 * (years - max_years))
        notes.append(f"asks {years}+ yrs")
    if any(_has(title, w.strip(".")) or w in title for w in cfg.get("senior_title_words", [])):
        penalty += 40
        notes.append("senior title")

    best = {"track": "", "score": 0, "matched": []}
    for name, t in cfg["tracks"].items():
        kws = t["keywords"]
        total = sum(kws.values())
        hit = [k for k in kws if _has(text, k)]
        raw = sum(kws[k] for k in hit)
        kw_points = min(1.0, raw / (0.55 * total)) * 60
        title_points = 25 if any(w in title for w in t["title_words"]) else 0
        s = max(0, min(100, round(kw_points + title_points + 15 - penalty)))
        if s > best["score"] or not best["track"]:
            best = {"track": name, "score": s, "matched": hit}
    best["notes"] = notes
    return best


# ------------------------------------------------------------------- fetching
def cmd_fetch(args, cfg, facts, con):
    companies = load_yaml(HERE / "companies.yaml")
    print("Fetching:")
    jobs = sources.fetch_all(companies, only=args.only.split(",") if args.only else None)
    new = 0
    for j in jobs:
        cur = con.execute(
            "INSERT OR IGNORE INTO jobs (uid,source,title,company,location,url,description,posted,remote,first_seen)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)",
            (j["id"], j["source"], j["title"], j["company"], j["location"], j["url"],
             j["description"], j["posted"], int(j["remote"]), today()),
        )
        new += cur.rowcount
    con.commit()
    print(f"\n{len(jobs)} fetched, {new} new.")
    rank(con, cfg, everything=False)
    if not jobs:
        print("Nothing came back. Check your internet connection, or the 'skipped' lines above.")


def rank(con, cfg, everything: bool):
    rows = con.execute("SELECT * FROM jobs" + ("" if everything else " WHERE score IS NULL")).fetchall()
    for r in rows:
        s = score_job(dict(r), cfg)
        con.execute("UPDATE jobs SET track=?, score=?, matched=?, notes=? WHERE n=?",
                    (s["track"], s["score"], ",".join(s["matched"]), "; ".join(s["notes"]), r["n"]))
    con.commit()
    print(f"Scored {len(rows)} jobs.")


def cmd_rank(args, cfg, facts, con):
    rank(con, cfg, everything=True)


# ---------------------------------------------------------------------- queue
def resume_path(cfg: dict, track: str) -> Path:
    return ROOT / cfg["tracks"][track]["resume"]


def build_queue(con, cfg, facts, top: int, min_score: int, track: str | None, use_ai: bool) -> tuple[str, int]:
    q = "SELECT * FROM jobs WHERE status='new' AND score>=?"
    params: list = [min_score]
    if track:
        q += " AND track=?"
        params.append(track)
    rows = con.execute(q + " ORDER BY score DESC, n DESC LIMIT ?", params + [top * 2 if use_ai else top]).fetchall()

    resume_cache: dict[str, str] = {}

    def resume_text(t: str) -> str:
        if t not in resume_cache:
            try:
                resume_cache[t] = ats.read_resume(resume_path(cfg, t))["text"]
            except Exception:  # missing or unreadable résumé: just skip the ATS line
                resume_cache[t] = ""
        return resume_cache[t]

    lines = [f"# Apply queue for {today()}", "",
             "Send each one yourself. Read the posting, fix the highlighted line in the draft, attach the matching résumé.",
             "Deeper checks for one job: `ats <id>` (résumé match) and `kit <id>` (cover letter + answers).", ""]
    shown = 0
    for r in rows:
        job = dict(r)
        review = ai.review_fit(job, job["track"], facts) if use_ai and ai.available() else {}
        if review and review.get("fit", 100) < 40:
            continue
        shown += 1
        if shown > top:
            break
        d = ai.draft(job, job["track"], facts)
        resume = cfg["tracks"][job["track"]]["resume"]
        rt = resume_text(job["track"])
        kw = f" · ATS keyword match **{ats.keyword_percent(rt, job, cfg)}%**" if rt else ""
        lines += [
            f"## {shown}. {job['title']} — {job['company']}",
            f"- **Score {job['score']}** · track `{job['track']}` · {job['location'] or 'n/a'} · via {job['source']} · id `{job['n']}`{kw}",
            f"- Link: {job['url']}",
            f"- Matched: {job['matched'] or 'none'}" + (f" · flags: {job['notes']}" if job["notes"] else ""),
            f"- Attach: `{resume}`",
        ]
        if review:
            lines.append(f"- AI fit: {review.get('fit')}/100 · gaps: {', '.join(review.get('gaps', [])) or 'none'}")
        lines += ["", f"**Email subject:** {d['email_subject']}", "", "```text", d["email_body"], "```", "",
                  f"**LinkedIn note:** {d['linkedin_note']}", "",
                  f"Next: `ats {job['n']}` · `kit {job['n']}` · after sending: `mark {job['n']} applied`", "", "---", ""]
    return "\n".join(lines), shown


def cmd_queue(args, cfg, facts, con):
    if args.ai and not ai.available():
        print("ANTHROPIC_API_KEY not set: using template drafts. (export it to enable AI review and drafting)")
    text, shown = build_queue(con, cfg, facts, args.top, args.min, args.track, args.ai)
    out = ROOT / "out" / f"queue-{today()}.md"
    out.write_text(text, encoding="utf-8")
    print(f"{shown} jobs written to {out.relative_to(ROOT)}")


# ------------------------------------------------------------- ATS / kit / Q&A
def _job_from_args(args, con) -> dict | None:
    """A job from the database (by id) or from a text file / stdin (--jd)."""
    if getattr(args, "jd", None):
        text = sys.stdin.read() if args.jd == "-" else Path(args.jd).read_text(encoding="utf-8")
        return {"n": "", "title": args.title or "", "company": args.company or "the company",
                "location": "", "url": "", "description": text, "track": ""}
    if args.n is None:
        return None
    return get_job(con, args.n)


def cmd_ats(args, cfg, facts, con):
    job = _job_from_args(args, con)
    if not job:
        print("Give a job id (from the queue) or --jd <file>. Example: ats 12   or   ats --jd posting.txt --title 'Backend Engineer'")
        return
    paths = [Path(args.resume)] if args.resume else [resume_path(cfg, t) for t in cfg["tracks"]]
    results = []
    for p in paths:
        if not p.exists():
            print(f"(skipping {p.name}: not found. Run: python resumes/build_resumes.py)")
            continue
        results.append(ats.analyse(ats.read_resume(p), job, cfg))
    if not results:
        return
    results.sort(key=lambda r: r["score"], reverse=True)
    best = results[0]

    if len(results) > 1:
        table = pd.DataFrame([{"resume": r["resume"], "score": r["score"], "verdict": r["verdict"].split(" (")[0],
                               "missing_required": int(((~r["terms"]["in_resume"]) & (r["terms"]["importance"] == "required")).sum())}
                              for r in results])
        print("Which résumé fits this job best?\n")
        print(table.to_string(index=False), "\n")
    discover = ats.discover_terms(job.get("title", ""), job.get("description", ""), cfg)
    print(ats.render(best, job, discover))

    out = ROOT / "out" / f"ats-{slug(job.get('company', 'job'))}-{job.get('n') or 'jd'}.csv"
    out.parent.mkdir(exist_ok=True)
    best["terms"].to_csv(out, index=False)
    print(f"\nKeyword table saved to {out.relative_to(ROOT)} (open it in pandas or Excel).")


def cmd_kit(args, cfg, facts, con):
    job = _job_from_args(args, con)
    if not job:
        print("Give a job id, e.g.: kit 12   (or --jd posting.txt --title '...' --company '...')")
        return
    track = args.track or job.get("track") or "backend"
    bank = apply_kit.load_bank()
    ats_text = ""
    rp = resume_path(cfg, track)
    if rp.exists():
        res = ats.analyse(ats.read_resume(rp), job, cfg)
        ats_text = ats.render(res, job)
    if args.ai and not ai.available():
        print("ANTHROPIC_API_KEY not set: using your own words and the templates.")
    try:
        tres = tailor_mod.tailor(job, cfg, facts, track=track, use_ai=args.ai)
        rel = tres["path"].relative_to(ROOT)
        ats_text += f"\n\nTailored résumé saved: {rel}  (ATS {tres['before']['score']} -> {tres['after']['score']})"
    except Exception as e:  # the kit is still useful without it
        ats_text += f"\n\n(tailored résumé skipped: {type(e).__name__}: {e})"
    text = apply_kit.build_kit(job, track, facts, bank, ats_text, args.ai)
    out = ROOT / "out" / f"kit-{job.get('n') or 'jd'}-{slug(job.get('company', 'job'))}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"Application kit written to {out.relative_to(ROOT)}")


def cmd_tailor(args, cfg, facts, con):
    job = _job_from_args(args, con)
    if not job:
        print("Give a job id, e.g.: tailor 12   (or --jd posting.txt --title '...' --company '...')")
        return
    if args.ai and not ai.available():
        print("ANTHROPIC_API_KEY not set: tailoring without AI (skills, order and keywords only).")
    res = tailor_mod.tailor(job, cfg, facts, track=args.track, use_ai=args.ai)
    print(tailor_mod.render(res, job))


def cmd_answers(args, cfg, facts, con):
    text = apply_kit.answers_markdown(apply_kit.load_bank(), facts, args.track)
    out = ROOT / "out" / "answers.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"Answer bank written to {out.relative_to(ROOT)}")


def cmd_ask(args, cfg, facts, con):
    bank = apply_kit.load_bank()
    job = get_job(con, args.job) if args.job else None
    track = args.track or (job or {}).get("track") or None
    key, score = apply_kit.closest(args.question, bank)
    hint = ""
    if key:
        hint = apply_kit.fill(apply_kit.answer_for(bank[key], track), apply_kit.context(job, facts))
    if ai.available():
        text = ai.answer(args.question, job, track or "backend", facts, hint)
        if text:
            print(text)
            return
    if not key:
        print("No close match in answers.yaml. Add this question to the bank (copy any entry as a template).")
        return
    print(f"(closest answer in your bank: '{bank[key]['q']}', match {score})\n")
    print(hint)
    if bank[key].get("tip"):
        print(f"\nTip: {bank[key]['tip']}")


# ------------------------------------------------------- tracking / analytics
def cmd_mark(args, cfg, facts, con):
    follow = (dt.date.today() + dt.timedelta(days=5)).isoformat() if args.status == "applied" else None
    applied = today() if args.status == "applied" else None
    cur = con.execute(
        "UPDATE jobs SET status=?, applied_at=COALESCE(?, applied_at), followup_at=COALESCE(?, followup_at),"
        " user_note=COALESCE(?, user_note) WHERE n=?",
        (args.status, applied, follow, args.note, args.n),
    )
    con.commit()
    print("updated" if cur.rowcount else f"no job with id {args.n}")


def cmd_followups(args, cfg, facts, con):
    df = pd.read_sql_query(
        "SELECT n, title, company, url, applied_at FROM jobs WHERE status='applied' AND followup_at<=? ORDER BY applied_at",
        con, params=(today(),))
    if df.empty:
        print("Nothing due. Apply to more jobs.")
        return
    for r in df.itertuples():
        print(f"[{r.n}] {r.title} @ {r.company} (applied {r.applied_at})\n    {r.url}")
    print("\nFollow-up that works: reply on the same thread, two lines, add ONE new thing "
          "(a new commit, a small demo, a fix to their site). Then `mark <id> applied` again to reset the clock.")


def cmd_stats(args, cfg, facts, con):
    df = pd.read_sql_query("SELECT status FROM jobs", con)
    counts = df["status"].value_counts() if not df.empty else pd.Series(dtype=int)
    print(f"Jobs in database: {len(df)}")
    for s in ("new", "applied", "interview", "offer", "rejected", "skip"):
        print(f"  {s:<10} {int(counts.get(s, 0))}")
    applied = sum(int(counts.get(s, 0)) for s in ("applied", "interview", "offer", "rejected"))
    if applied:
        wins = int(counts.get("interview", 0)) + int(counts.get("offer", 0))
        print(f"Interview rate: {100 * wins / applied:.0f}% of {applied} applications")


def _skill_pattern(skill: str) -> str:
    return r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9+#])"


def cmd_insights(args, cfg, facts, con):
    df = pd.read_sql_query("SELECT track, title, description FROM jobs", con)
    if df.empty:
        print("No jobs yet. Run `fetch` first.")
        return
    text = (df["title"] + " " + df["description"]).str.lower()
    skills = cfg.get("skills_universe", [])
    # One True/False column per skill: does each posting mention it?
    found = pd.DataFrame({s: text.str.contains(_skill_pattern(s), regex=True) for s in skills})
    overall = (found.mean() * 100).round(1).sort_values(ascending=False)
    by_track = (found.groupby(df["track"].replace("", "none")).mean() * 100).round(1).T
    table = by_track.assign(all=overall).sort_values("all", ascending=False)
    out = ROOT / "out" / "skill_demand.csv"
    out.parent.mkdir(exist_ok=True)
    table.rename_axis("skill").to_csv(out)
    print(f"Skill demand across {len(df)} postings (% of postings that mention the skill):\n")
    print(table.head(20).to_string())
    print(f"\nSaved to {out.relative_to(ROOT)}. Read LEARN_PANDAS.md: this whole table is 6 lines of pandas.")


def cmd_export(args, cfg, facts, con):
    df = pd.read_sql_query(
        "SELECT n, status, score, track, title, company, location, source, url, matched, notes, posted, first_seen, applied_at "
        "FROM jobs ORDER BY score DESC", con)
    out = ROOT / "out"
    out.mkdir(exist_ok=True)
    df.to_csv(out / "jobs.csv", index=False)
    msg = f"{len(df)} jobs -> out/jobs.csv"
    try:
        df.to_excel(out / "jobs.xlsx", index=False)
        msg += " and out/jobs.xlsx"
    except Exception:  # openpyxl not installed: CSV is enough
        pass
    print(msg + ". Open in Excel, or load in pandas: pd.read_csv('out/jobs.csv')")


# ------------------------------------------------------------------------ CLI
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="jobhunt.py", description="Job-hunt kit. Run with no command for the menu.")
    sub = p.add_subparsers(dest="cmd")

    f = sub.add_parser("fetch", help="pull and score new jobs")
    f.add_argument("--only", help="comma list, e.g. remotive,hn,greenhouse")
    f.set_defaults(fn=cmd_fetch)

    sub.add_parser("rank", help="re-score every job").set_defaults(fn=cmd_rank)

    q = sub.add_parser("queue", help="today's apply list with drafts")
    q.add_argument("--top", type=int, default=25)
    q.add_argument("--min", type=int, default=35)
    q.add_argument("--track", choices=["backend", "fullstack", "data"])
    q.add_argument("--ai", action="store_true")
    q.set_defaults(fn=cmd_queue)

    a = sub.add_parser("ats", help="ATS check: résumé vs one job")
    a.add_argument("n", type=int, nargs="?", help="job id from the queue")
    a.add_argument("--jd", help="a text file with the job description ('-' to paste it)")
    a.add_argument("--title", help="job title (with --jd)")
    a.add_argument("--company", help="company (with --jd)")
    a.add_argument("--resume", help="check one specific résumé (.docx/.pdf/.txt) instead of all three")
    a.set_defaults(fn=cmd_ats)

    k = sub.add_parser("kit", help="cover letter + ready answers for one job")
    k.add_argument("n", type=int, nargs="?")
    k.add_argument("--jd"); k.add_argument("--title"); k.add_argument("--company")
    k.add_argument("--track", choices=["backend", "fullstack", "data"])
    k.add_argument("--ai", action="store_true")
    k.set_defaults(fn=cmd_kit)

    tl = sub.add_parser("tailor", help="reshape your résumé for one posting")
    tl.add_argument("n", type=int, nargs="?")
    tl.add_argument("--jd"); tl.add_argument("--title"); tl.add_argument("--company")
    tl.add_argument("--track", choices=["backend", "fullstack", "data"])
    tl.add_argument("--ai", action="store_true")
    tl.set_defaults(fn=cmd_tailor)

    an = sub.add_parser("answers", help="your whole answer bank as one file")
    an.add_argument("--track", choices=["backend", "fullstack", "data"])
    an.set_defaults(fn=cmd_answers)

    ak = sub.add_parser("ask", help="best answer to any application question")
    ak.add_argument("question")
    ak.add_argument("--job", type=int)
    ak.add_argument("--track", choices=["backend", "fullstack", "data"])
    ak.set_defaults(fn=cmd_ask)

    m = sub.add_parser("mark", help="track an application")
    m.add_argument("n", type=int)
    m.add_argument("status", choices=["applied", "skip", "interview", "offer", "rejected", "new"])
    m.add_argument("--note")
    m.set_defaults(fn=cmd_mark)

    sub.add_parser("followups", help="who to nudge").set_defaults(fn=cmd_followups)
    sub.add_parser("stats", help="your funnel").set_defaults(fn=cmd_stats)
    sub.add_parser("insights", help="skill demand across postings").set_defaults(fn=cmd_insights)
    sub.add_parser("export", help="jobs to CSV/Excel").set_defaults(fn=cmd_export)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    if not args.cmd:
        print(GUIDE)
        return
    cfg = load_yaml(HERE / "config.yaml")
    facts = load_yaml(ROOT / "facts.yaml")
    con = connect()
    args.fn(args, cfg, facts, con)


if __name__ == "__main__":
    main()
