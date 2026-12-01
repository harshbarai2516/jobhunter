"""Optional AI layer. Works without any key: falls back to honest templates.

With ANTHROPIC_API_KEY set, Claude (a) reviews fit and (b) drafts outreach.
Both are told to use ONLY the facts in facts.yaml: no invented experience.
Set CLAUDE_MODEL to change the model. Uses plain HTTPS, no extra package.
"""
from __future__ import annotations

import json
import os
import re

import requests

API = "https://api.anthropic.com/v1/messages"
MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")


def available() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def _ask(system: str, user: str, max_tokens: int = 900) -> str:
    r = requests.post(
        API,
        headers={
            "x-api-key": os.environ["ANTHROPIC_API_KEY"],
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json={"model": MODEL, "max_tokens": max_tokens, "system": system,
              "messages": [{"role": "user", "content": user}]},
        timeout=60,
    )
    r.raise_for_status()
    return "".join(b.get("text", "") for b in r.json().get("content", []))


def _json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0)) if m else {}


def facts_block(facts: dict) -> str:
    keep = {k: facts.get(k) for k in ("name", "education", "dsa", "experience", "extra_projects", "github", "portfolio")}
    return json.dumps(keep, ensure_ascii=False, indent=1)


RULES = (
    "You help a junior developer (0-2 years) in India apply for jobs. "
    "Use ONLY the facts provided. Never invent employers, numbers, projects or skills. "
    "Anything in [[double brackets]] is unknown: do not mention it. "
    "If a requirement is not covered by the facts, say so plainly as a gap."
)


def review_fit(job: dict, track: str, facts: dict) -> dict:
    """Returns {fit: 0-100, reasons: [...], gaps: [...]} or {} on failure."""
    prompt = (
        f"FACTS ABOUT THE CANDIDATE:\n{facts_block(facts)}\n\n"
        f"TARGET TRACK: {track}\n\nJOB: {job['title']} at {job['company']} ({job['location']})\n"
        f"{job['description'][:4500]}\n\n"
        'Reply with JSON only: {"fit": 0-100, "reasons": ["max 3 short"], "gaps": ["max 3 short"]}'
    )
    try:
        return _json(_ask(RULES, prompt, 400))
    except Exception:
        return {}


def draft(job: dict, track: str, facts: dict) -> dict:
    """Returns {email_subject, email_body, linkedin_note}. Falls back to a template."""
    if available():
        prompt = (
            f"FACTS ABOUT THE CANDIDATE:\n{facts_block(facts)}\n\n"
            f"TARGET TRACK: {track}\n\nJOB: {job['title']} at {job['company']} ({job['location']})\n"
            f"{job['description'][:4500]}\n\n"
            "Write outreach to the hiring manager or founder. Rules: email body under 110 words; "
            "open with ONE specific thing about the company or role (taken from the posting, not flattery); "
            "link the portfolio and GitHub once; one concrete proof from the facts; end by asking for a short chat. "
            "No clichés (\"passionate\", \"hard-working\", \"I am writing to\"). LinkedIn note under 280 characters. "
            'Reply with JSON only: {"email_subject": "...", "email_body": "...", "linkedin_note": "..."}'
        )
        try:
            out = _json(_ask(RULES, prompt, 700))
            if out.get("email_body"):
                return out
        except Exception:
            pass
    return template_draft(job, track, facts)


def template_draft(job: dict, track: str, facts: dict) -> dict:
    name = facts.get("name", "")
    first = name.split()[0] if name else ""
    portfolio = facts.get("portfolio", "")
    github = facts.get("github", "")
    angle = {
        "backend": "building REST APIs with Node.js, Express, Prisma and SQL",
        "fullstack": "shipping full products across Next.js, React and Node.js",
        "data": "turning raw data into answers with Python and SQL",
    }.get(track, "building complete products end to end")
    subject = f"{job['title']} at {job['company']}: {name}"
    body = (
        f"Hi,\n\n"
        f"I saw the {job['title']} role at {job['company']}. "
        f"I'm a developer (B.Tech, Pune University) focused on {angle}. "
        f"I build things end to end, and you can see my work here: {portfolio} and {github}.\n\n"
        f"[[Add one sentence on why THIS company: something specific from their product or posting.]]\n\n"
        f"Could we have a short call this week? I can also send a small demo relevant to the role.\n\n"
        f"Thanks,\n{first}"
    )
    note = (f"Hi, I'm {first}, a developer focused on {angle}. I saw {job['company']} is hiring for "
            f"{job['title']}. I'd love to chat. Portfolio: {portfolio}")[:290]
    return {"email_subject": subject, "email_body": body, "linkedin_note": note}


def cover_letter(job: dict, track: str, facts: dict, template: str) -> str:
    """Rewrites the template into a specific, honest cover letter. Returns '' on failure."""
    if not available():
        return ""
    prompt = (
        f"FACTS ABOUT THE CANDIDATE:\n{facts_block(facts)}\n\nTARGET TRACK: {track}\n\n"
        f"JOB: {job['title']} at {job['company']} ({job['location']})\n{job['description'][:4500]}\n\n"
        f"TEMPLATE TO IMPROVE (keep its structure and the sign-off):\n{template}\n\n"
        "Write the finished cover letter. Rules: under 230 words; the first paragraph must contain ONE specific "
        "thing about this company or role taken from the posting (no flattery); connect 2 concrete requirements "
        "from the posting to things the candidate really did; no clichés ('passionate', 'hard-working', "
        "'I am writing to'). Where a fact is unknown (a number, a project result), keep a [[double-bracket]] "
        "placeholder so the candidate fills it. Output only the letter."
    )
    try:
        return _ask(RULES, prompt, 700).strip()
    except Exception:
        return ""


def answer(question: str, job: dict | None, track: str, facts: dict, bank_hint: str) -> str:
    """Tailors an answer to a free-form application question. Returns '' on failure."""
    if not available():
        return ""
    jobtxt = (f"JOB: {job['title']} at {job['company']}\n{job['description'][:3500]}\n\n" if job else "")
    prompt = (
        f"FACTS ABOUT THE CANDIDATE:\n{facts_block(facts)}\n\nTARGET TRACK: {track}\n\n{jobtxt}"
        f"CANDIDATE'S OWN PRE-WRITTEN ANSWER TO A SIMILAR QUESTION (use its voice and facts):\n{bank_hint}\n\n"
        f"QUESTION: {question}\n\nWrite the answer in first person, plain and specific, under 150 words unless the "
        "question needs more. Keep [[double-bracket]] placeholders for any fact you do not have. Output only the answer."
    )
    try:
        return _ask(RULES, prompt, 500).strip()
    except Exception:
        return ""


def tailor_summary(job: dict, track: str, facts: dict, base_summary: str) -> str:
    """Rewrites the résumé summary to mirror the posting's language. Adds no new facts."""
    if not available():
        return ""
    prompt = (
        f"FACTS ABOUT THE CANDIDATE:\n{facts_block(facts)}\n\nTARGET TRACK: {track}\n\n"
        f"JOB: {job['title']} at {job['company']}\n{job['description'][:4000]}\n\n"
        f"CURRENT SUMMARY:\n{base_summary}\n\n"
        "Rewrite the summary in 45-60 words so it uses the posting's own key terms where they are TRUE for the "
        "candidate (they are true only if they appear in the facts or the current summary). Do not add skills, "
        "years, employers or numbers. Keep [[double-bracket]] placeholders untouched. Output only the summary."
    )
    try:
        return " ".join(_ask(RULES, prompt, 300).split())
    except Exception:
        return ""
