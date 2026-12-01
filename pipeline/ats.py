"""Our own ATS checker: compare a résumé with ONE job description before you apply.

    python pipeline/jobhunt.py ats 12                       # a job from your database
    python pipeline/jobhunt.py ats --jd posting.txt         # a job description saved in a text file
    python pipeline/jobhunt.py ats 12 --resume resumes/X.docx

Real applicant-tracking systems differ, and none publishes its exact formula, so this is an
honest, explainable approximation of what they and recruiters look for:

   60  keyword coverage   skills in the posting that your résumé actually contains
   10  title alignment    does your header/summary speak the posting's language?
   10  experience fit     does the posting ask for more years than you have?
   10  ATS-safe format    one column, no tables or images, standard headings, contact info
   10  writing quality    bullets that start with a verb and carry numbers

Every number is a pandas DataFrame, so you can print, sort, filter and export it.
Read LEARN_PANDAS.md to see how each step works.

Honesty rule: the checker tells you which keywords are MISSING. Add one only if it is true.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pandas as pd

from textutil import STOPWORDS, _has, required_years

ACTION_VERBS = set(
    """built designed developed implemented created shipped deployed optimized optimised reduced improved integrated
    automated analysed analyzed led launched migrated refactored tested wrote engineered architected delivered collected
    cleaned modelled modeled trained evaluated measured scored drafted deduplicated added fixed designed established
    streamlined introduced maintained configured documented published presented organized organised owned drove
    increased decreased cut accelerated secured validated extracted visualised visualized processed managed""".split()
)

SECTION_ALIASES = {
    "summary": ["summary", "profile", "objective", "about"],
    "skills": ["skills", "technical skills", "tech stack"],
    "experience": ["experience", "work experience", "internship", "internships", "employment"],
    "projects": ["projects", "project"],
    "education": ["education", "academics"],
}

DEFAULT_SYNONYMS = {
    "node.js": ["nodejs", "node js"],
    "next.js": ["nextjs", "next js"],
    "express": ["express.js", "expressjs"],
    "postgres": ["postgresql", "psql"],
    "javascript": ["ecmascript"],
        "react": ["react.js", "reactjs"],
    "rest": ["restful", "rest api", "rest apis"],
    "llm": ["llms", "large language model", "large language models", "generative ai", "genai"],
    "rag": ["retrieval augmented generation", "retrieval-augmented generation"],
    "machine learning": ["ml"],
    "ci/cd": ["cicd", "ci cd", "github actions"],
    "power bi": ["powerbi"],
    "mongodb": ["mongo"],
    "kubernetes": ["k8s"],
    "scikit-learn": ["sklearn", "scikit learn"],
    "aws": ["amazon web services"],
    "gcp": ["google cloud"],
}


# --------------------------------------------------------------------- reading
def read_resume(path: str | Path) -> dict:
    """Returns {'text', 'bullets', 'tables', 'images', 'name'} for .docx, .txt, .md or .pdf."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".docx":
        from docx import Document

        doc = Document(path)
        lines, bullets = [], []
        for p in doc.paragraphs:
            t = p.text.strip()
            if not t:
                continue
            lines.append(t)
            if "list" in (p.style.name or "").lower() or t[:1] in "•-–*":
                bullets.append(t.lstrip("•-–* ").strip())
        xml = doc.element.xml
        images = len(doc.inline_shapes) + xml.count("<w:pict") + xml.count("<wp:anchor")
        return {"text": "\n".join(lines), "bullets": bullets, "tables": len(doc.tables),
                "images": images, "name": path.name}
    if suffix in (".txt", ".md"):
        text = path.read_text(encoding="utf-8")
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        bullets = [l.lstrip("•-–* ").strip() for l in lines if l[:1] in "•-–*"]
        return {"text": "\n".join(lines), "bullets": bullets, "tables": 0, "images": 0, "name": path.name}
    if suffix == ".pdf":
        text = ""
        try:
            from pypdf import PdfReader

            text = "\n".join((pg.extract_text() or "") for pg in PdfReader(str(path)).pages)
        except Exception:
            try:
                text = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True).stdout
            except Exception as e:  # noqa: BLE001
                raise RuntimeError("Could not read the PDF. Install pypdf (pip install pypdf) or use the .docx.") from e
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        bullets = [l.lstrip("•-–* ").strip() for l in lines if l[:1] in "•-–*"]
        return {"text": "\n".join(lines), "bullets": bullets, "tables": 0, "images": 0, "name": path.name}
    raise ValueError(f"Unsupported résumé type: {suffix} (use .docx, .pdf, .txt or .md)")


# ------------------------------------------------------------- job description
def vocabulary(cfg: dict) -> dict[str, list[str]]:
    """term -> list of spellings. Built from your config so you control it:
    skills_universe + every track keyword + synonyms."""
    syn = {**DEFAULT_SYNONYMS, **(cfg.get("synonyms") or {})}
    terms = set(cfg.get("skills_universe", [])) | set(syn)
    for t in cfg.get("tracks", {}).values():
        terms |= set(t.get("keywords", {}))
    return {t: [t] + syn.get(t, []) for t in sorted(terms)}


def _present(text: str, spellings: list[str]) -> bool:
    return any(_has(text, s) for s in spellings)


def jd_terms(title: str, description: str, cfg: dict) -> pd.DataFrame:
    """One row per skill the posting mentions: term, importance, mentions, weight."""
    text = f"{title}\n{description}".lower()
    # Everything after phrases like "nice to have" / "preferred" counts as optional.
    m = re.search(r"(nice to have|preferred|bonus|good to have|would be a plus|desirable|plus points?)", text)
    required_zone, optional_zone = (text[: m.start()], text[m.start():]) if m else (text, "")
    rows = []
    for term, spellings in vocabulary(cfg).items():
        if not _present(text, spellings):
            continue
        mentions = sum(len(re.findall(r"(?<![a-z0-9])" + re.escape(s) + r"(?![a-z0-9+#])", text)) for s in spellings)
        importance = "required" if _present(required_zone, spellings) else "preferred"
        weight = 3.0 if importance == "required" else 1.0
        weight += 1.0 if _present(title.lower(), spellings) else 0.0   # in the job title: very important
        weight += min(2, mentions - 1) * 0.5                            # repeated mentions matter more
        rows.append({"term": term, "importance": importance, "mentions": mentions, "weight": weight})
    cols = ["term", "importance", "mentions", "weight"]
    return pd.DataFrame(rows, columns=cols)


def discover_terms(title: str, description: str, cfg: dict, top: int = 15) -> pd.DataFrame:
    """Frequent words in the posting that are NOT in your vocabulary: candidates to add to config.yaml."""
    words = re.findall(r"[a-zA-Z][a-zA-Z+#.\-]{2,}", f"{title} {description}".lower())
    known = {s for sp in vocabulary(cfg).values() for s in sp}
    s = pd.Series([w.strip(".-") for w in words])
    s = s[~s.isin(STOPWORDS) & ~s.isin(known)]
    return s.value_counts().head(top).rename_axis("word").reset_index(name="count")


# ------------------------------------------------------------------- the checks
def _clean(t: str) -> str:
    """Text with every unfilled [[placeholder]] removed. A placeholder is not a fact yet,
    so it must never earn keyword points."""
    return re.sub(r"\[\[.*?\]\]", " ", t, flags=re.S)


def check_format(resume: dict) -> pd.DataFrame:
    text = resume["text"]
    low = text.lower()
    words = len(re.findall(r"\w+", text))
    heads = {k: any(re.search(r"(^|\n)\s*" + re.escape(a) + r"\b", low) for a in al) for k, al in SECTION_ALIASES.items()}
    found = sum(heads.values())
    email = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text) is not None
    phone = re.search(r"(\+?\d[\d\s-]{8,}\d)", text) is not None
    rows = [
        ("No tables (ATS reads them out of order)", 2 if resume["tables"] == 0 else 0, 2,
         "" if resume["tables"] == 0 else f"{resume['tables']} table(s) found: use plain paragraphs"),
        ("No images or text boxes", 2 if resume["images"] == 0 else 0, 2,
         "" if resume["images"] == 0 else "images or text boxes found: ATS cannot read them"),
        ("Email and phone present", (1 if email else 0) + (1 if phone else 0), 2,
         "" if email and phone else ("missing email " if not email else "") + ("missing phone number" if not phone else "")),
        ("Standard section headings", 2 if found >= 4 else (1 if found == 3 else 0), 2,
         "found: " + ", ".join(k for k, v in heads.items() if v) + (" | missing: " + ", ".join(k for k, v in heads.items() if not v) if found < 5 else "")),
        ("Sensible length (250-800 words)", 2 if 250 <= words <= 800 else 1 if 150 <= words <= 1000 else 0, 2, f"{words} words"),
    ]
    return pd.DataFrame(rows, columns=["check", "points", "max", "note"])


def check_quality(resume: dict) -> pd.DataFrame:
    bullets = [b for b in (_clean(b).strip() for b in resume["bullets"]) if b]
    n = len(bullets)
    if n == 0:
        return pd.DataFrame([("Bullets start with a strong verb", 0, 5, "no filled-in bullets yet (placeholders do not count)"),
                             ("Bullets contain numbers", 0, 5, "no filled-in bullets yet (placeholders do not count)")],
                            columns=["check", "points", "max", "note"])
    first = pd.Series([re.sub(r"^[^a-zA-Z]+", "", b).split(" ")[0].lower().rstrip(",") for b in bullets])
    verb_share = first.isin(ACTION_VERBS).mean()
    num_share = pd.Series(bullets).str.contains(r"\d").mean()
    return pd.DataFrame(
        [("Bullets start with a strong verb", round(5 * verb_share, 1), 5, f"{int(verb_share * n)} of {n} bullets"),
         ("Bullets contain numbers", round(5 * num_share, 1), 5, f"{int(num_share * n)} of {n} bullets (numbers prove impact)")],
        columns=["check", "points", "max", "note"],
    )


def analyse(resume: dict, job: dict, cfg: dict) -> dict:
    """Runs every check. Returns a dict with the score and the DataFrames behind it."""
    text = _clean(resume["text"]).lower()
    title, desc = job.get("title", ""), job.get("description", "")

    # 1. keywords: 60 points
    terms = jd_terms(title, desc, cfg)
    spell = vocabulary(cfg)
    terms["in_resume"] = [_present(text, spell[t]) for t in terms["term"]]
    total_w = terms["weight"].sum()
    kw_share = (terms.loc[terms["in_resume"], "weight"].sum() / total_w) if total_w else 0.0
    kw_points = round(60 * kw_share, 1)

    # 2. title alignment: 10 points. Do the posting's title words appear in header + summary?
    tw = [w for w in re.findall(r"[a-z+#.]{3,}", title.lower()) if w not in STOPWORDS]
    head = text[:700]
    title_share = (sum(_has(head, w) for w in tw) / len(tw)) if tw else 1.0
    title_points = round(10 * title_share, 1)

    # 3. experience fit: 10 points
    years = required_years(f"{title}\n{desc}".lower())
    max_years = cfg.get("experience_max_years", 3)
    exp_points = 10 if years <= max_years else max(0, 10 - 3 * (years - max_years))

    # 4 + 5. format and quality: 20 points
    fmt, qual = check_format(resume), check_quality(resume)

    placeholders = resume["text"].count("[[")
    parts = pd.DataFrame([
        ("Keyword coverage", kw_points, 60, f"{int(terms['in_resume'].sum())} of {len(terms)} posting skills found"),
        ("Title alignment", title_points, 10, "posting title words in your header/summary"),
        ("Experience fit", exp_points, 10, f"posting asks {years}+ yrs" if years else "no explicit years required"),
        ("ATS-safe format", fmt["points"].sum(), 10, "see format table"),
        ("Writing quality", round(qual["points"].sum(), 1), 10, "see quality table"),
    ], columns=["part", "points", "max", "note"])
    score = int(round(parts["points"].sum()))

    ready = placeholders == 0
    verdict = ("APPLY" if score >= 75 else "TWEAK FIRST" if score >= 60 else "TAILOR OR SKIP")
    if not ready:
        verdict = "NOT READY (fill the yellow [[...]] fields first)"
    return {"score": score, "verdict": verdict, "ready": ready, "placeholders": placeholders, "parts": parts,
            "terms": terms, "format": fmt, "quality": qual, "years": years, "resume": resume["name"]}


def keyword_percent(resume_text: str, job: dict, cfg: dict) -> int:
    """Quick keyword-only match (0-100). Used by `queue` to show a score next to every job."""
    terms = jd_terms(job.get("title", ""), job.get("description", ""), cfg)
    if terms.empty:
        return 0
    spell = vocabulary(cfg)
    text = _clean(resume_text).lower()
    hit = terms["term"].map(lambda t: _present(text, spell[t]))
    return int(round(100 * terms.loc[hit, "weight"].sum() / terms["weight"].sum()))


# ------------------------------------------------------------------- reporting
def render(result: dict, job: dict, discover: pd.DataFrame | None = None) -> str:
    out = [f"ATS check: {result['resume']}  vs  {job.get('title', '?')} @ {job.get('company', '?')}", "=" * 72,
           f"SCORE {result['score']}/100  ->  {result['verdict']}", ""]
    out += ["Where the points come from:", result["parts"].to_string(index=False), ""]
    t = result["terms"]
    miss = t[~t["in_resume"]].sort_values("weight", ascending=False)
    hit = t[t["in_resume"]].sort_values("weight", ascending=False)
    out.append("Skills the posting wants that your résumé HAS: " + (", ".join(hit["term"]) or "none"))
    if miss.empty:
        out.append("Missing skills: none")
    else:
        out.append("")
        out.append("MISSING (most important first). Add one ONLY if it is true for you:")
        out.append(miss[["term", "importance", "mentions", "weight"]].to_string(index=False))
    if result["placeholders"]:
        out += ["", f"!! {result['placeholders']} yellow [[...]] placeholder(s) are still in this résumé. Fill or delete them."]
    bad = pd.concat([result["format"], result["quality"]])
    bad = bad[bad["points"] < bad["max"]]
    if not bad.empty:
        out += ["", "Fixes for format and writing:", bad[["check", "points", "max", "note"]].to_string(index=False)]
    if discover is not None and not discover.empty:
        out += ["", "Frequent words in the posting that are not in your vocabulary (add real skills to config.yaml):",
                discover.to_string(index=False)]
    if result["years"] > 3:
        out += ["", f"Heads up: it asks for {result['years']}+ years. Apply only if the rest fits strongly, and say so honestly."]
    return "\n".join(out)
