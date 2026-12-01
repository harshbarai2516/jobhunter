"""Job sources: only public APIs and feeds that are meant to be read by programs.

No scraping of LinkedIn, Indeed, Naukri or Glassdoor: their terms forbid it, they
block it, and accounts get banned. Each fetcher returns a list of dicts shaped like
`Job` below and never raises: a failing source is reported and skipped.

Parsers were written from each provider's public documentation. If a provider
changes its format, only that one function needs a tweak, and `fetch` will tell
you which source returned nothing.
"""
from __future__ import annotations

import html
import re
import time
from typing import Callable, Iterable

import requests

UA = "jobhunt-personal-tool/1.0 (+personal job search; contact via GitHub)"
TIMEOUT = 25


def _get(url: str, **kw):
    r = requests.get(url, headers={"User-Agent": UA, **kw.pop("headers", {})}, timeout=TIMEOUT, **kw)
    r.raise_for_status()
    return r


def strip_html(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<(script|style).*?</\1>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>|</p>|</li>|</div>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", text)).strip()


def job(source, ext_id, title, company, location, url, description, posted="", remote=False):
    return {
        "id": f"{source}:{ext_id}",
        "source": source,
        "title": (title or "").strip(),
        "company": (company or "").strip(),
        "location": (location or "").strip(),
        "url": url or "",
        "description": strip_html(description)[:12000],
        "posted": str(posted or "")[:25],
        "remote": bool(remote),
    }


# ---- aggregators (free, no key) ---------------------------------------------
def remotive() -> list[dict]:
    """https://remotive.com/api/remote-jobs (please keep the link back to Remotive)."""
    data = _get("https://remotive.com/api/remote-jobs", params={"category": "software-dev", "limit": 300}).json()
    return [
        job("remotive", j.get("id"), j.get("title"), j.get("company_name"),
            j.get("candidate_required_location") or "Remote", j.get("url"),
            j.get("description"), j.get("publication_date"), True)
        for j in data.get("jobs", [])
    ]


def remoteok() -> list[dict]:
    """https://remoteok.com/api (terms: link back to the job page; do not hide the source)."""
    data = _get("https://remoteok.com/api").json()
    out = []
    for j in data:
        if not isinstance(j, dict) or not j.get("id"):  # first element is a legal notice
            continue
        out.append(job("remoteok", j.get("id"), j.get("position"), j.get("company"),
                       j.get("location") or "Remote", j.get("url") or j.get("apply_url"),
                       (j.get("description") or "") + " " + " ".join(j.get("tags") or []),
                       j.get("date"), True))
    return out


def arbeitnow() -> list[dict]:
    """https://www.arbeitnow.com/api/job-board-api (mostly Europe, many visa-sponsoring remote roles)."""
    data = _get("https://www.arbeitnow.com/api/job-board-api").json()
    return [
        job("arbeitnow", j.get("slug"), j.get("title"), j.get("company_name"),
            j.get("location") or ("Remote" if j.get("remote") else ""), j.get("url"),
            (j.get("description") or "") + " " + " ".join(j.get("tags") or []),
            j.get("created_at"), j.get("remote"))
        for j in data.get("data", [])
    ]


def hn_whoishiring() -> list[dict]:
    """Hacker News monthly 'Who is hiring?' thread through the Algolia API.
    Posts come straight from founders and engineers: high signal, little competition."""
    q = _get("https://hn.algolia.com/api/v1/search_by_date",
             params={"query": "Ask HN: Who is hiring?", "tags": "story,author_whoishiring", "hitsPerPage": 5}).json()
    story = next((h for h in q.get("hits", []) if "who is hiring" in (h.get("title") or "").lower()), None)
    if not story:
        return []
    thread = _get(f"https://hn.algolia.com/api/v1/items/{story['objectID']}").json()
    out = []
    for c in thread.get("children", []):
        text = strip_html(c.get("text") or "")
        if len(text) < 60:
            continue
        first = text.split("\n")[0]
        company = first.split("|")[0].strip()[:80]
        out.append(job("hn", c.get("id"), first[:140], company, first, f"https://news.ycombinator.com/item?id={c.get('id')}",
                       text, c.get("created_at"), "remote" in text.lower()))
    return out


# ---- company boards on applicant-tracking systems (open JSON) ---------------
def greenhouse(slug: str) -> list[dict]:
    data = _get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", params={"content": "true"}).json()
    return [
        job(f"gh-{slug}", j.get("id"), j.get("title"), slug, (j.get("location") or {}).get("name", ""),
            j.get("absolute_url"), j.get("content"), j.get("updated_at"))
        for j in data.get("jobs", [])
    ]


def lever(slug: str) -> list[dict]:
    data = _get(f"https://api.lever.co/v0/postings/{slug}", params={"mode": "json"}).json()
    return [
        job(f"lv-{slug}", j.get("id"), j.get("text"), slug, (j.get("categories") or {}).get("location", ""),
            j.get("hostedUrl"), j.get("descriptionPlain") or j.get("description"), j.get("createdAt"))
        for j in data
    ]


def ashby(slug: str) -> list[dict]:
    data = _get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}").json()
    return [
        job(f"ab-{slug}", j.get("id"), j.get("title"), slug, j.get("location", ""), j.get("jobUrl") or j.get("applyUrl"),
            j.get("descriptionPlain") or j.get("descriptionHtml"), j.get("publishedAt"), j.get("isRemote"))
        for j in data.get("jobs", [])
    ]


AGGREGATORS: dict[str, Callable[[], list[dict]]] = {
    "remotive": remotive, "remoteok": remoteok, "arbeitnow": arbeitnow, "hn": hn_whoishiring,
}
BOARDS: dict[str, Callable[[str], list[dict]]] = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby}


def fetch_all(companies: dict, only: Iterable[str] | None = None, log=print) -> list[dict]:
    """Runs every source. Returns all jobs; logs a line per source."""
    jobs: list[dict] = []
    wanted = set(only) if only else None

    def run(label: str, fn: Callable[[], list[dict]]):
        try:
            got = fn()
            log(f"  {label:<28} {len(got):>4} jobs")
            jobs.extend(got)
        except requests.HTTPError as e:
            code = e.response.status_code if e.response is not None else "?"
            log(f"  {label:<28} skipped (HTTP {code})")
        except Exception as e:  # network, JSON, schema drift: never stop the whole run
            log(f"  {label:<28} skipped ({type(e).__name__}: {str(e)[:70]})")
        time.sleep(0.6)  # be polite

    for name, fn in AGGREGATORS.items():
        if wanted and name not in wanted:
            continue
        run(name, fn)
    for kind, fn in BOARDS.items():
        if wanted and kind not in wanted:
            continue
        for slug in (companies or {}).get(kind) or []:
            run(f"{kind}/{slug}", lambda s=slug, f=fn: f(s))
    return jobs
