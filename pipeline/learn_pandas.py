"""A guided pandas tour, using YOUR job data (or demo data if you have none yet).

    python pipeline/learn_pandas.py            # prints every step with its result
    python pipeline/learn_pandas.py --pause    # wait for Enter between steps

Each step shows the code, then runs it. Copy any line into a Python shell / notebook and change it.
Read LEARN_PANDAS.md alongside.
"""
from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

import pandas as pd

pd.set_option("display.width", 130)
pd.set_option("display.max_columns", 30)

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "out" / "jobs.db"

DEMO = [
    ("Backend Engineer", "Acme", "Remote (India)", "backend", 82, "new", 1, "remotive"),
    ("Full Stack Developer", "Bolt", "Pune, India", "fullstack", 74, "applied", 0, "greenhouse"),
    ("Data Analyst", "Crux", "Bengaluru, India", "data", 68, "new", 0, "lever"),
    ("Node.js Developer", "Delta", "Remote (Global)", "backend", 91, "interview", 1, "arbeitnow"),
    ("React Developer", "Echo", "Remote (Global)", "fullstack", 55, "skip", 1, "remoteok"),
    ("Python Developer", "Flux", "Mumbai, India", "backend", 63, "applied", 0, "ashby"),
    ("Junior Data Scientist", "Gamma", "Remote (India)", "data", 71, "new", 1, "remotive"),
    ("Backend Engineer", "Helix", "Remote (Global)", "backend", 77, "applied", 1, "hn"),
]


def load() -> tuple[pd.DataFrame, str]:
    if DB.exists():
        con = sqlite3.connect(DB)
        try:
            df = pd.read_sql_query(
                "SELECT n, title, company, location, track, score, status, remote, source FROM jobs", con)
        except Exception:
            df = pd.DataFrame()
        con.close()
        if len(df) >= 5:
            return df, "your real jobs"
    df = pd.DataFrame(DEMO, columns=["title", "company", "location", "track", "score", "status", "remote", "source"])
    df.insert(0, "n", range(1, len(df) + 1))
    return df, "DEMO data (run `fetch` first to use your real jobs)"


STEPS = [
    ("1. A DataFrame is a table",
     "A DataFrame = rows (one per job) + named columns. `head()` shows the first rows.",
     "df.head()"),
    ("2. Shape and types",
     "`shape` is (rows, columns). `dtypes` tells you which columns are numbers vs text.",
     "print(df.shape)\nprint(df.dtypes)"),
    ("3. Pick one column (a Series)",
     "Square brackets with a column name give one column.",
     "df['score'].describe()"),
    ("4. Filter rows",
     "A condition gives True/False per row; use it inside [] to keep the True rows.",
     "df[df['score'] >= 70]"),
    ("5. Combine conditions",
     "Use & (and), | (or), and wrap each condition in ( ).",
     "df[(df['score'] >= 70) & (df['remote'] == 1)]"),
    ("6. Sort",
     "`sort_values` orders rows; `ascending=False` puts big numbers first.",
     "df.sort_values('score', ascending=False)[['title', 'company', 'score']].head(5)"),
    ("7. Count categories",
     "`value_counts` = how many rows per distinct value.",
     "df['track'].value_counts()"),
    ("8. Group and aggregate",
     "`groupby` splits by a column, then you summarise each group. This is the most useful pandas idea.",
     "df.groupby('track')['score'].agg(['count', 'mean', 'max']).round(1)"),
    ("9. Add a new column",
     "Assign to a new column name. Here: label each job by score band.",
     "df['band'] = pd.cut(df['score'], [0, 60, 75, 100], labels=['low', 'ok', 'strong'])\ndf[['title', 'score', 'band']].head()"),
    ("10. Text columns",
     "`.str` gives string tools: contains, lower, split...",
     "df[df['title'].str.contains('backend', case=False)][['title', 'company']]"),
    ("11. Your application funnel",
     "Group by status to see how many jobs are new / applied / interview.",
     "df['status'].value_counts().rename_axis('status').reset_index(name='jobs')"),
    ("12. Pivot table",
     "Rows = track, columns = status, cells = counts. Excel pivot tables, in one line.",
     "pd.crosstab(df['track'], df['status'])"),
    ("13. Missing data",
     "`isna().sum()` counts blanks per column; `fillna` replaces them.",
     "print(df.isna().sum())"),
    ("14. Save and reload",
     "CSV opens in Excel; `read_csv` brings it back.",
     "df.to_csv('out/learn_demo.csv', index=False)\nprint(pd.read_csv('out/learn_demo.csv').shape)"),
]


def run(pause: bool = False, out=print) -> int:
    df, label = load()
    out(f"Using {label}: {len(df)} rows\n")
    (ROOT / "out").mkdir(exist_ok=True)
    ns = {"pd": pd, "df": df.copy()}
    for title, why, code in STEPS:
        out("=" * 70)
        out(title)
        out(why)
        out("\n>>> " + code.replace("\n", "\n>>> ") + "\n")
        lines = code.split("\n")
        # run all but the last line as statements; evaluate the last line to show its value
        last = lines[-1]
        body = "\n".join(lines[:-1])
        if body:
            exec(body, ns)
        try:
            val = eval(last, ns)
            if val is not None:
                out(str(val))
        except SyntaxError:
            exec(last, ns)
        out("")
        if pause:
            input("(Enter for next) ")
    out("Done. Now try your own questions in a Python shell:\n"
        "  import pandas as pd; df = pd.read_csv('out/jobs.csv')   # after `jobhunt.py export`")
    return len(STEPS)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pause", action="store_true")
    run(ap.parse_args().pause)
