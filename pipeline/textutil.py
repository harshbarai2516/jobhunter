"""Small text helpers shared by the scorer, the ATS checker and the kit builder."""
from __future__ import annotations

import re


def _has(text: str, word: str) -> bool:
    """True if `word` appears in `text` as a whole word (so 'java' does not match 'javascript').
    The lookarounds say: not preceded/followed by a letter or digit (and not followed by + or #,
    so 'c' does not match 'c++')."""
    return re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9+#])", text) is not None


def required_years(text: str) -> int:
    """Largest 'N years' figure that looks like an experience requirement."""
    best = 0
    for m in re.finditer(r"(\d{1,2})\s*\+?\s*(?:-|–|to)?\s*(\d{1,2})?\s*\+?\s*(?:years?|yrs?)\b", text):
        ctx = text[max(0, m.start() - 60): m.end() + 60]
        if "experience" in ctx or "exp" in ctx:
            n = int(m.group(1))
            if n <= 20:
                best = max(best, n)
    return best


STOPWORDS = set(
    """a an and are as at be but by for from has have in is it its of on or our that the their this to we with you your
    will can may not more most other such than then there these they those was were what when where which who
    work working team role job company experience years year ability strong good great new using use used about across
    also into over per out up any all each both including etc us""".split()
)
