"""Cover letters and ready-to-paste answers, built from answers.yaml and templates/.

Works fully offline from your own words. With ANTHROPIC_API_KEY (and --ai) the same material
is tailored to the specific posting. Nothing is sent anywhere: you copy and paste.
"""
from __future__ import annotations

import difflib
import re
from pathlib import Path

import yaml

import ai

ROOT = Path(__file__).resolve().parent.parent
KIT_QUESTIONS = ["tell_me_about_yourself", "why_this_role", "why_hire_me", "strengths", "weakness",
                 "biggest_project", "how_do_you_use_ai", "expected_salary", "notice_period", "relocation"]


def load_bank() -> dict:
    return yaml.safe_load((ROOT / "answers.yaml").read_text(encoding="utf-8")) or {}


def context(job: dict | None, facts: dict) -> dict:
    job = job or {}
    return {
        "{name}": facts.get("name", ""),
        "{company}": job.get("company") or "[[Company]]",
        "{role}": job.get("title") or "[[Role]]",
        "{portfolio}": facts.get("portfolio", ""),
        "{github}": facts.get("github", ""),
        "{email}": facts.get("email", ""),
    }


def fill(text: str, ctx: dict) -> str:
    for k, v in ctx.items():
        text = text.replace(k, str(v))
    return text.strip()


def answer_for(entry: dict, track: str | None) -> str:
    if "list" in entry:
        return "\n".join(f"- {x}" for x in entry["list"])
    return (entry.get(track or "") or entry.get("default") or "").strip()


def cover_letter(job: dict, track: str, facts: dict, bank: dict, use_ai: bool = False) -> str:
    tpl_path = ROOT / "templates" / f"cover_letter_{track}.md"
    if not tpl_path.exists():
        tpl_path = ROOT / "templates" / "cover_letter_default.md"
    proof = (bank.get("proof_line") or {}).get(track) or (bank.get("proof_line") or {}).get("default", "")
    ctx = context(job, facts)
    ctx.update({
        "{hook}": f"[[One or two sentences about something specific at {job.get('company') or 'the company'}: "
                  "their product, a recent launch, or a line in the posting that excited you.]]",
        "{proof}": proof,
        "{bring}": "[[Two concrete things from the posting you can do in your first months.]]",
    })
    text = fill(tpl_path.read_text(encoding="utf-8"), ctx)
    if use_ai and ai.available():
        better = ai.cover_letter(job, track, facts, text)
        if better:
            return better
    return text


def build_kit(job: dict, track: str, facts: dict, bank: dict, ats_text: str = "", use_ai: bool = False) -> str:
    ctx = context(job, facts)
    out = [f"# Application kit: {job['title']} at {job['company']}", "",
           f"- Posting: {job['url']}", f"- Track: `{track}` · {job.get('location') or 'n/a'}", "",
           "Everything below is copy-and-paste. Fix every [[highlighted]] part first; delete the brackets when done.", ""]
    if ats_text:
        out += ["## 1. ATS check", "", "```text", ats_text, "```", ""]
    out += ["## 2. Cover letter", "", "```text", cover_letter(job, track, facts, bank, use_ai), "```", ""]
    out += ["## 3. Answers to the questions companies usually ask", ""]
    for key in KIT_QUESTIONS:
        entry = bank.get(key)
        if not entry:
            continue
        text = fill(answer_for(entry, track), ctx)
        if use_ai and ai.available() and key in ("why_this_role", "why_hire_me", "biggest_project"):
            better = ai.answer(entry["q"], job, track, facts, text)
            text = better or text
        out += [f"### {entry['q']}", "", "```text", text, "```"]
        if entry.get("tip"):
            out.append(f"*Tip: {entry['tip']}*")
        out.append("")
    qs = bank.get("questions_for_interviewer")
    if qs:
        out += ["## 4. Questions to ask them", "", answer_for(qs, None), ""]
    out += ["---", "Anything else asked? `python pipeline/jobhunt.py ask \"their question\" --job " + str(job.get("n", "")) + "`", ""]
    return "\n".join(out)


def answers_markdown(bank: dict, facts: dict, track: str | None = None) -> str:
    """The whole bank as one file, ready to open beside an application form."""
    ctx = context(None, facts)
    out = ["# My answer bank (copy and paste)", "",
           "Fill every [[highlighted]] part once in `answers.yaml`, then re-run `python pipeline/jobhunt.py answers`.", "",
           "Contents: " + " · ".join(f"[{bank[k]['q']}](#{k})" for k in bank if k != "proof_line" and isinstance(bank[k], dict) and "q" in bank[k]), ""]
    for key, entry in bank.items():
        if key == "proof_line" or not isinstance(entry, dict) or "q" not in entry:
            continue
        out += [f'<a id="{key}"></a>', f"## {entry['q']}", ""]
        if entry.get("alt"):
            out.append("*Also asked as: " + "; ".join(entry["alt"]) + "*")
            out.append("")
        out += ["```text", fill(answer_for(entry, track), ctx), "```"]
        variants = [t for t in ("backend", "fullstack", "data") if entry.get(t) and t != track]
        for t in variants:
            out += ["", f"Variant for the **{t}** track:", "```text", fill(entry[t], ctx), "```"]
        if entry.get("tip"):
            out += ["", f"> Tip: {entry['tip']}"]
        out.append("")
    return "\n".join(out)


def closest(question: str, bank: dict) -> tuple[str | None, float]:
    """Finds the bank entry whose question wording is nearest to `question`."""
    qn = re.sub(r"[^a-z0-9 ]", " ", question.lower())
    qwords = set(qn.split())
    best, score = None, 0.0
    for key, entry in bank.items():
        if not isinstance(entry, dict) or "q" not in entry:
            continue
        for phrase in [entry["q"]] + list(entry.get("alt", [])):
            pn = re.sub(r"[^a-z0-9 ]", " ", phrase.lower())
            seq = difflib.SequenceMatcher(None, qn, pn).ratio()
            words = set(pn.split())
            overlap = len(qwords & words) / max(1, len(qwords | words))
            s = 0.5 * seq + 0.5 * overlap
            if s > score:
                best, score = key, s
    return (best if score >= 0.25 else None), round(score, 2)
