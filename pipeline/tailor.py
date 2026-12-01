"""Tailors your résumé to ONE job description, honestly.

    python pipeline/jobhunt.py tailor 12                    # a job from your database
    python pipeline/jobhunt.py tailor --jd posting.txt --title "Backend Engineer" --company Acme
    python pipeline/jobhunt.py tailor 12 --ai               # also rewrites the summary (needs ANTHROPIC_API_KEY)

What it does (all of it is true to your facts):
  * picks the best of your three tracks for this posting
  * moves the skills the posting asks for to the front of every skills line
  * adds a "Relevant to this role" line using only skills you have (résumé or skills_bank in facts.yaml)
  * puts your most relevant project first and the most relevant bullets first
  * mirrors the posting's role in the headline and adds a one-line "strengths for this role" sentence
  * shows the ATS score BEFORE and AFTER, and the keywords you still do not cover

What it will never do: add a skill, tool, number or employer you do not have. If a keyword is
missing, it tells you, and you add it to skills_bank in facts.yaml only if it is genuinely true.
"""
from __future__ import annotations

import copy
import importlib.util
import re
import sys
from pathlib import Path

import pandas as pd

import ai
import ats
from textutil import _has

ROOT = Path(__file__).resolve().parent.parent
TRACK_KEYS = {"backend": "Backend_Engineer", "fullstack": "Full_Stack_Engineer", "data": "Data_Analyst_Scientist"}
MAX_BULLETS = 11  # keeps the résumé on one page
GENERIC = {"ai", "api", "testing", "excel"}  # too vague to list as a skill on their own


def load_builder():
    spec = importlib.util.spec_from_file_location("build_resumes", ROOT / "resumes" / "build_resumes.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["build_resumes"] = mod
    spec.loader.exec_module(mod)
    return mod


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:30] or "job"


def _clean(t: str) -> str:
    return t.replace("[[", "").replace("]]", "")


def split_top(text: str) -> list[str]:
    """Splits 'a, b (c, d), e' on commas that are not inside () or [[ ]]."""
    parts, depth, cur = [], 0, ""
    i = 0
    while i < len(text):
        ch = text[i]
        if text.startswith("[[", i):
            depth += 1
            cur += "[["
            i += 2
            continue
        if text.startswith("]]", i):
            depth -= 1
            cur += "]]"
            i += 2
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
        i += 1
    if cur.strip():
        parts.append(cur.strip())
    return parts


def relevance(text: str, terms: pd.DataFrame, spell: dict) -> float:
    """Sum of the weights of the posting's skills that appear in `text`."""
    low = _clean(text).lower()
    return float(sum(w for t, w in zip(terms["term"], terms["weight"]) if ats._present(low, spell[t])))


def _canon(term: str) -> str:
    """Display form for a skill keyword."""
    special = {"node.js": "Node.js", "next.js": "Next.js", "rest": "REST APIs", "llm": "LLM APIs", "rag": "RAG",
               "sql": "SQL", "postgres": "PostgreSQL", "postgresql": "PostgreSQL", "mysql": "MySQL", "typescript": "TypeScript",
               "javascript": "JavaScript", "express": "Express.js", "prisma": "Prisma", "python": "Python",
               "react": "React", "react native": "React Native", "tailwind": "Tailwind CSS", "pandas": "pandas",
               "numpy": "NumPy", "git": "Git", "docker": "Docker", "aws": "AWS", "mongodb": "MongoDB",
               "scikit-learn": "scikit-learn", "power bi": "Power BI", "tableau": "Tableau", "etl": "ETL",
               "ci/cd": "CI/CD", "graphql": "GraphQL", "redis": "Redis", "framer": "Framer Motion"}
    return special.get(term, term.title() if " " in term else term)


def tailor(job: dict, cfg: dict, facts: dict, track: str | None = None, use_ai: bool = False,
           out_dir: Path | None = None) -> dict:
    build = load_builder()
    spell = ats.vocabulary(cfg)
    terms = ats.jd_terms(job.get("title", ""), job.get("description", ""), cfg)
    changes: list[str] = []

    # --- baseline: your standard résumés, built fresh from facts.yaml
    base_dir = ROOT / "out" / "tailored" / "_base"
    bases = {}
    for t, key in TRACK_KEYS.items():
        p = build.build(key, build.TRACKS[key], facts, base_dir / f"{key}.docx")
        bases[t] = ats.analyse(ats.read_resume(p), job, cfg)
    if not track:
        track = max(bases, key=lambda t: bases[t]["score"])
        changes.append(f"Chose the '{track}' résumé: highest ATS score of your three ({bases[track]['score']}).")
    before = bases[track]

    key = TRACK_KEYS[track]
    td = copy.deepcopy(build.TRACKS[key])

    # --- 1. skills lines: matching items first
    jd_words = [s for t in terms["term"] for s in spell[t]]
    for i, (label, text) in enumerate(td["skills"]):
        items = split_top(text)
        hit = [it for it in items if any(_has(_clean(it).lower(), w) for w in jd_words)]
        rest = [it for it in items if it not in hit]
        if hit and items != hit + rest:
            td["skills"][i] = (label, ", ".join(hit + rest))
            changes.append(f"Skills > {label}: moved {', '.join(_clean(h) for h in hit[:4])} to the front.")

    # --- 2. "Relevant to this role": only skills you really have
    have_text = _clean(build_text(td, facts)).lower()
    bank = [str(s) for s in (facts.get("skills_bank") or [])]
    bank_text = " ".join(bank).lower()
    relevant = []
    for t, w in sorted(zip(terms["term"], terms["weight"]), key=lambda x: -x[1]):
        if t in GENERIC:
            continue
        if ats._present(have_text, spell[t]) or ats._present(bank_text, spell[t]):
            name = _canon(t)
            if name.lower() not in {r.lower() for r in relevant}:
                relevant.append(name)
    if len(relevant) >= 3:
        td["skills"].insert(0, ("Relevant to this role", ", ".join(relevant[:10])))
        changes.append(f"Added a 'Relevant to this role' skills line: {', '.join(relevant[:6])}...")

    # --- 3. headline + summary
    top3 = relevant[:3]
    td["tagline"] = " · ".join(relevant[:5]) if len(relevant) >= 3 else td["tagline"]
    if top3:
        td["summary"] = td["summary"].rstrip() + f" Strongest with {', '.join(top3[:-1])}{' and ' if len(top3) > 1 else ''}{top3[-1]}, which this role calls for."
        changes.append("Added one summary sentence naming your strongest skills that match the posting.")
    if use_ai:
        rewritten = ai.tailor_summary(job, track, facts, td["summary"].format(degree="{degree}", school="{school}"))
        if rewritten:
            td["summary"] = rewritten.replace("{", "{{").replace("}", "}}") if ("{degree}" not in rewritten) else rewritten
            changes.append("Summary rewritten by AI to mirror the posting. READ IT: make sure every claim is true.")
        elif not ai.available():
            changes.append("(AI summary skipped: set ANTHROPIC_API_KEY to enable --ai)")

    # --- 4. projects: most relevant first; most relevant bullets first; stay on one page
    scored = []
    for pr in td["projects"]:
        pr["bullets"] = [pr["bullets"][0]] + sorted(pr["bullets"][1:], key=lambda b: -relevance(b, terms, spell))
        scored.append((relevance(" ".join([pr["name"], pr["stack"]] + pr["bullets"]), terms, spell), pr))
    ordered = [pr for _, pr in sorted(scored, key=lambda x: -x[0])]
    if [p["name"] for p in ordered] != [p["name"] for p in td["projects"]]:
        changes.append(f"Projects reordered: '{_clean(ordered[0]['name'])}' now comes first (most relevant).")
    td["projects"] = ordered
    total = sum(len(p["bullets"]) for p in ordered)
    for pr in reversed(ordered):
        while total > MAX_BULLETS and len(pr["bullets"]) > 1:
            pr["bullets"].pop()
            total -= 1
    if total < sum(len(p["bullets"]) for p in build.TRACKS[key]["projects"]):
        changes.append("Trimmed the least relevant bullets to keep the résumé to one page.")

    # --- 5. build and compare
    out_dir = out_dir or ROOT / "out" / "tailored"
    path = out_dir / f"Harsh_Barai_{_slug(job.get('company', 'company'))}_{_slug(job.get('title', 'role'))}.docx"
    build.build(key, td, facts, path)
    after = ats.analyse(ats.read_resume(path), job, cfg)
    t_after = after["terms"]
    still_missing = t_after[~t_after["in_resume"]].sort_values("weight", ascending=False)
    return {"track": track, "path": path, "before": before, "after": after, "changes": changes,
            "still_missing": still_missing, "terms": t_after}


def build_text(track_def: dict, facts: dict) -> str:
    """All text the résumé would contain, for 'do I really have this skill' checks."""
    parts = [track_def["summary"]] + [t for _, t in track_def["skills"]]
    for p in track_def["projects"]:
        parts += [p["name"], p["stack"]] + p["bullets"]
    parts += [str(b) for e in (facts.get("experience") or []) for b in e.get("bullets", [])]
    return "\n".join(parts)


def render(result: dict, job: dict) -> str:
    b, a = result["before"], result["after"]
    out = [f"Tailored résumé for {job.get('title', '?')} @ {job.get('company', '?')}", "=" * 72,
           f"ATS score: {b['score']} -> {a['score']}   ({a['verdict']})", "", "What changed:"]
    out += [f"  - {c}" for c in result["changes"]] or ["  (nothing to change: it already fits well)"]
    miss = result["still_missing"]
    if miss.empty:
        out += ["", "No posting skills missing."]
    else:
        out += ["", "Still missing. These are NOT on your résumé. Add one to skills_bank in facts.yaml ONLY if it is true:",
                miss[["term", "importance", "weight"]].to_string(index=False)]
    if a["placeholders"]:
        out += ["", f"!! {a['placeholders']} yellow [[...]] placeholder(s) remain: fill or delete them before sending."]
    out += ["", f"Saved: {result['path'].relative_to(ROOT)}",
            "Next: open it, check every line is true, save as PDF (File > Save as PDF), then apply."]
    return "\n".join(out)
