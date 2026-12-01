#!/usr/bin/env python3
"""Builds three ATS-friendly one-page résumés from ../facts.yaml.

    python resumes/build_resumes.py

Single column, standard headings, no tables or images (so applicant-tracking
systems parse them correctly). Anything in [[double brackets]] is highlighted
yellow: those are facts only you know. Fill them in, rebuild, and make sure no
yellow is left before you send a résumé.
"""

import re
import sys
from pathlib import Path

import yaml
from docx import Document
from docx.enum.text import WD_COLOR_INDEX, WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent
INK = RGBColor(0x11, 0x11, 0x11)
ACCENT = RGBColor(0x0B, 0x4F, 0x6C)

OPS_LIVE = "opsflow-nine-alpha.vercel.app"

# ----------------------------------------------------------------------------
# What differs between the three résumés.
#  backend   -> APIs, auth, schema, deployment (OpsFlow) + data pipeline
#  fullstack -> interface + API end to end (OpsFlow, AlmaHotels)
#  data      -> analysis and dashboards (job-market analysis, OpsFlow analytics)
# Bullets written as [[...]] describe work you have NOT finished or numbers you
# have not measured yet. Fill them in honestly or delete them.
# Rule for every bullet: strong past-tense verb + what you built + the tech + the result.
# ----------------------------------------------------------------------------
TRACKS = {
    "Backend_Engineer": {
        "title": "Backend Engineer",
        "tagline": "Node.js · Express · TypeScript · PostgreSQL · Prisma · REST APIs",
        "summary": (
            "Backend-focused full-stack engineer with professional experience since August 2025 building "
            "real-time, multi-user web applications for clients. Develops Express.js and TypeScript APIs with "
            "WebSocket communication, ships through GitHub-based CI/CD workflows, and designs PostgreSQL schemas "
            "with Prisma. Built and deployed OpsFlow, a multi-role business platform with JWT authentication and "
            "role-based access control. Completed Anthropic's Building with the Claude API course; solved 100+ LeetCode problems."
        ),
        "skills": [
            ("Languages", "JavaScript, TypeScript, Python, SQL"),
            (
                "Backend",
                "Node.js, Express.js, REST API design, WebSockets (real-time), JWT authentication, role-based access control (RBAC), input validation, Prisma ORM, PostgreSQL, MySQL",
            ),
            (
                "AI / LLM",
                "Claude API, prompt design, tool use, retrieval-augmented generation (RAG) fundamentals, embeddings",
            ),
            ("Tools", "Git, GitHub (team collaboration), CI/CD, Vercel, Render"),
            ("Frontend", "Next.js, React, Tailwind CSS"),
            (
                "Foundations",
                "Data structures and algorithms, OOP, DBMS, operating systems, networking basics",
            ),
        ],
        "projects": [
            {
                "name": "OpsFlow: business operations API and platform (deployed)",
                "stack": f"Node.js, Express, TypeScript, Prisma, PostgreSQL, Next.js   |   {OPS_LIVE}",
                "bullets": [
                    "Built and deployed a REST API (Node.js, Express, TypeScript) with 10 resource groups, including auth, customers, products, inventory, orders, invoices, payments and analytics, backed by PostgreSQL through Prisma",
                    "Secured the API with JWT authentication (HTTP-only cookies, bcrypt) and role-based access control for four roles (Admin, Manager, Employee, Viewer), enforced in middleware with helmet and CORS configured",
                    "Designed a relational schema with foreign keys linking customers, orders, invoices, payments and inventory; built analytics endpoints for revenue, outstanding balances, order status and low-stock products",
                    "Deployed the API and database on Render and the frontend on Vercel; resolved CORS, cross-origin cookie and migration issues using logs, and added a health-check endpoint that verifies the database connection",
                ],
            },
            {
                "name": "Job-intelligence pipeline",
                "stack": "Python, SQLite/SQL, public job-board APIs",
                "bullets": [
                    "Built a Python ETL pipeline that collects job postings from public job-board APIs, removes duplicates and stores them in SQL",
                    "Scored each posting against role profiles using skill-match and experience filters; added an optional LLM step that drafts outreach from verified facts",
                    "Analysed the collected postings to rank the most requested skills and used the results to prioritise my learning plan",
                ],
            },
            {
                "name": "Personal portfolio (interactive, scroll-driven)",
                "stack": "Next.js 16, React 19, TypeScript, Tailwind CSS, Framer Motion",
                "bullets": [
                    "Built a typed data-access layer so content can move from local files to a backend API without changing any UI component",
                    "Implemented a scroll-linked SVG path animation, a canvas cursor effect and stacked project cards, with support for reduced-motion preferences",
                ],
            },
        ],
    },
    "Full_Stack_Engineer": {
        "title": "Full-Stack Engineer",
        "tagline": "Next.js · React · Node.js · TypeScript · PostgreSQL · Prisma",
        "summary": (
            "Full-stack engineer with professional experience since August 2025 delivering real-time web "
            "applications for clients with Next.js, Express.js and WebSockets. Builds responsive interfaces and the "
            "secure APIs behind them, works in GitHub-based team workflows with CI/CD, and has independently built and "
            "deployed OpsFlow and AlmaHotels. Completed Anthropic's Building with the Claude API course; solved 100+ LeetCode problems."
        ),
        "skills": [
            (
                "Frontend",
                "Next.js, React, TypeScript, Tailwind CSS, Redux Toolkit, Context API, Framer Motion",
            ),
            (
                "Backend",
                "Node.js, Express.js, REST APIs, WebSockets (real-time), JWT authentication, Prisma ORM, PostgreSQL, MySQL",
            ),
            (
                "AI / LLM",
                "Claude API, prompt design, streaming responses, tool use, RAG fundamentals",
            ),
            ("Languages", "JavaScript, TypeScript, Python, SQL"),
            (
                "Tools and foundations",
                "Git, GitHub (team collaboration), CI/CD, Vercel, Render, data structures and algorithms, responsive UI",
            ),
        ],
        "projects": [
            {
                "name": "OpsFlow: business operations platform (deployed)",
                "stack": f"Next.js, React, TypeScript, Node.js, Express, Prisma, PostgreSQL   |   {OPS_LIVE}",
                "bullets": [
                    "Built and deployed a full-stack operations platform for small distributors, connecting customers, products, inventory, orders, invoices and payments, using Next.js, Express, TypeScript and PostgreSQL",
                    "Implemented JWT authentication (HTTP-only cookies, bcrypt) and server-side role-based access control for Admin, Manager, Employee and Viewer roles, enforced in API middleware rather than only in the UI",
                    "Modelled orders, invoices and payments as related records with Prisma; built a dashboard showing revenue trends, outstanding balances, order status and low-stock products",
                    "Deployed the frontend on Vercel and the API and database on Render; debugged CORS, cross-origin cookie and migration issues using logs and request/response analysis",
                ],
            },
            {
                "name": "AlmaHotels: hotel discovery web app (deployed)",
                "stack": "React, Vite, Tailwind CSS, Redux Toolkit, Context API, React Router   |   almahotels.vercel.app",
                "bullets": [
                    "Built a responsive hotel discovery app with country-based browsing, detailed hotel pages with amenities, a featured-hotels carousel and a paginated blog",
                    "Managed application state with Redux Toolkit and Context API; implemented a wishlist persisted in localStorage and a dark-mode toggle",
                    "Structured the codebase into reusable components, pages, context and service layers, and deployed it on Vercel",
                ],
            },
            {
                "name": "Personal portfolio (interactive, scroll-driven)",
                "stack": "Next.js 16, React 19, TypeScript, Tailwind CSS, Framer Motion",
                "bullets": [
                    "Designed and built an interactive ocean-dive portfolio with a scroll-linked SVG path, depth gauge, canvas cursor effect and stacked project cards",
                    "Used typed data-access functions so content can move to a backend without component changes; supports reduced-motion preferences and keyboard navigation",
                ],
            },
        ],
    },
    "Data_Analyst_Scientist": {
        "title": "Data Analyst / Data Scientist",
        "tagline": "Python · SQL · Analysis · LLM-assisted insights",
        "summary": (
            "Python- and SQL-first developer with professional full-stack experience since August 2025 who turns messy data into decisions. "
            "Collects and cleans data, stores it in SQL, analyses it, and presents the "
            "result in an interface people can use. Uses LLMs to extract and summarise unstructured text "
            "and checks their output against the data. Solved 100+ LeetCode problems."
        ),
        "skills": [
            (
                "Analysis",
                "Python ([[pandas, NumPy, Matplotlib: keep only what you have used]]), SQL, exploratory data analysis, basic statistics",
            ),
            (
                "Data engineering",
                "ETL pipelines, public APIs and JSON, SQL schemas (PostgreSQL), data cleaning and deduplication, Prisma",
            ),
            (
                "AI / LLM",
                "LLM APIs for extraction and summarisation, prompt design, evaluating model output [[keep only what you can explain]]",
            ),
            (
                "Presentation",
                "Dashboards and data visualisation in React / Next.js, charts, clear written findings",
            ),
            (
                "Foundations",
                "Data structures and algorithms, JavaScript, TypeScript, Git and GitHub",
            ),
        ],
        "projects": [
            {
                "name": "Job-market skills analysis (India and remote)",
                "stack": "Python, SQL, public job-board APIs, [[pandas, charts]]",
                "bullets": [
                    "[[Collected and cleaned N job postings from N public APIs; deduplicated and stored them in SQL]]",
                    "[[Found that SKILL appears in X% of backend postings versus Y% for data roles; published the findings as a short write-up or dashboard]]",
                    "[[Used an LLM to extract required skills and years of experience from free text; checked accuracy on a hand-labelled sample of N postings (X% correct)]]",
                ],
            },
            {
                "name": "OpsFlow: operations dashboard and analytics (deployed)",
                "stack": f"Next.js, TypeScript, Express, Prisma, PostgreSQL, SQL   |   {OPS_LIVE}",
                "bullets": [
                    "Built an operations platform for small distributors and designed the relational PostgreSQL schema linking customers, products, inventory, orders, invoices and payments",
                    "Created analytics endpoints and a dashboard showing sales and collections, outstanding amounts, order status breakdown, revenue trends, low-stock products and recent payments",
                    "Deployed the frontend on Vercel and the API and database on Render, with role-based access so analytics are visible only to permitted roles",
                ],
            },
            {
                "name": "Personal portfolio (interactive, scroll-driven)",
                "stack": "Next.js 16, React 19, TypeScript, Framer Motion",
                "bullets": [
                    "Built an animated, data-driven portfolio that shows the front-end skills needed to ship dashboards, not just analyse data in notebooks",
                ],
            },
        ],
    },
}


# ----------------------------------------------------------------------------
# docx helpers
# ----------------------------------------------------------------------------
def set_cell_bottom_border(paragraph, color="0B4F6C", size=6):
    pPr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)
    pPr.append(borders)


def runs(paragraph, text, *, bold=False, italic=False, size=None, color=None):
    """Adds text; [[bracketed]] parts are highlighted yellow and keep their brackets."""
    for part in re.split(r"(\[\[.*?\]\])", text):
        if not part:
            continue
        r = paragraph.add_run(part)
        r.bold = bold
        r.italic = italic
        if size:
            r.font.size = Pt(size)
        r.font.color.rgb = color or INK
        if part.startswith("[["):
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    return paragraph


def tight(p, before=0, after=0, line=1.0):
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line
    return p


def heading(doc, text):
    p = doc.add_paragraph()
    tight(p, before=7, after=2)
    runs(p, text.upper(), bold=True, size=10, color=ACCENT)
    set_cell_bottom_border(p)
    p.paragraph_format.keep_with_next = True


def bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    tight(p, after=0.5)
    p.paragraph_format.left_indent = Mm(4.5)
    p.paragraph_format.first_line_indent = Mm(-3.5)
    runs(p, text, size=9.5)


def build(track_key, track, facts, path=None):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)  # A4
    sec.left_margin = sec.right_margin = Mm(15)
    sec.top_margin, sec.bottom_margin = Mm(12), Mm(11)

    base = doc.styles["Normal"]
    base.font.name = "Calibri"
    base.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    base.font.size = Pt(9.5)

    # header
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tight(p)
    runs(p, facts["name"], bold=True, size=20)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tight(p, after=1)
    runs(p, track["title"], bold=True, size=11, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tight(p, after=1)
    runs(p, track["tagline"], size=9)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tight(p, after=2)
    contact = [facts["email"], facts["phone"], facts["city"]]
    runs(p, "  |  ".join(str(c) for c in contact), size=9)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tight(p)
    links = [facts["github"], facts["linkedin"], facts["portfolio"]]
    runs(p, "  |  ".join(str(c) for c in links), size=9)

    # summary
    heading(doc, "Summary")
    p = doc.add_paragraph()
    tight(p)
    ed = facts["education"]
    runs(
        p,
        track["summary"].format(degree=ed["degree"].split(",")[0], school=ed["school"]),
        size=9.5,
    )

    # skills
    heading(doc, "Technical skills")
    for label, text in track["skills"]:
        p = doc.add_paragraph()
        tight(p, after=0.5)
        runs(p, f"{label}: ", bold=True, size=9.5)
        runs(p, text, size=9.5)

    # experience (only if given)
    exp = facts.get("experience") or []
    if exp:
        heading(doc, "Experience")
        for e in exp:
            p = doc.add_paragraph()
            tight(p, before=1)
            runs(p, f"{e['role']}, {e['org']}", bold=True, size=9.5)
            runs(p, f"   {e['dates']}", italic=True, size=9)
            for b in e.get("bullets", []):
                bullet(doc, b)

    # projects
    heading(doc, "Projects")
    projects = list(track["projects"]) + list(facts.get("extra_projects") or [])
    for pr in projects:
        p = doc.add_paragraph()
        tight(p, before=1.5)
        runs(p, pr["name"], bold=True, size=9.5)
        runs(p, f"   {pr['stack']}", italic=True, size=9)
        for b in pr["bullets"]:
            bullet(doc, b)

    # education
    heading(doc, "Education")
    p = doc.add_paragraph()
    tight(p)
    runs(p, f"{ed['degree']}, {ed['school']}", bold=True, size=9.5)
    runs(p, f"   {ed['years']}   |   {ed['score']}", size=9)
    p = doc.add_paragraph()
    tight(p, before=1)
    runs(p, "Problem solving: ", bold=True, size=9.5)
    runs(p, facts["dsa"], size=9.5)

    # certifications (only if given; `tracks` optionally limits which résumés)
    certs = [
        c
        for c in (facts.get("certifications") or [])
        if not c.get("tracks") or track_key in c["tracks"]
    ]
    if certs:
        heading(doc, "Certifications")
        for c in certs:
            p = doc.add_paragraph()
            tight(p, before=1)
            runs(p, str(c["name"]), bold=True, size=9.5)
            detail = ", ".join(
                str(c[k]) for k in ("issuer", "date", "link") if c.get(k)
            )
            runs(p, f"   {detail}", size=9)

    path = Path(path) if path else OUT / f"Harsh_Barai_{track_key}.docx"
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
    return path


def main():
    facts = yaml.safe_load((ROOT / "facts.yaml").read_text(encoding="utf-8"))
    for key, track in TRACKS.items():
        path = build(key, track, facts)
        print("wrote", path.relative_to(ROOT))
    print(
        "\nNext: open each file, replace every yellow [[...]], delete what is not true,"
    )
    print("then re-run this script after editing facts.yaml.")


if __name__ == "__main__":
    sys.exit(main())