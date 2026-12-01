# Learn pandas with your own job data

pandas is a Python library for **tables**. Think "Excel, but you write the formulas as code, so you can repeat them on 10 rows or 10 million".

Run the guided tour (14 steps, each shows code then result):

```
python pipeline/learn_pandas.py
```

It uses your real jobs once you've run `fetch`; before that it uses 8 demo rows.

## The 6 ideas that cover 90% of use

| Idea | Code | Excel equivalent |
|---|---|---|
| Load a table | `df = pd.read_csv("out/jobs.csv")` | Open file |
| Look at it | `df.head()`, `df.shape`, `df.columns` | Scroll |
| One column | `df["score"]` | Click column letter |
| Filter rows | `df[df["score"] >= 70]` | Filter |
| Sort | `df.sort_values("score", ascending=False)` | Sort |
| Group + summarise | `df.groupby("track")["score"].mean()` | Pivot table |

Rules that trip beginners:
- Filtering with several conditions: `(a) & (b)` or `(a) | (b)`. Parentheses are required; `and`/`or` do not work.
- Most operations return a **new** table; they don't change `df` unless you assign: `df["band"] = ...`.
- `df["x"]` is one column (a *Series*); `df[["x", "y"]]` (double brackets) is a smaller table.

## Where the kit already uses pandas
- `ats.py`: the posting's keywords are a DataFrame (term, importance, weight, in_resume); the score is sums over it.
- `insights`: `value_counts` over skills mentioned in postings.
- `stats` / `followups`: filtering by status and date.
- `export`: `df.to_csv` / `to_excel`.

Open `pipeline/jobhunt.py` and search `pd.` to see each one; they are short.

## Exercises (use `out/jobs.csv` after `python pipeline/jobhunt.py export`)
1. How many jobs per `source`? (`value_counts`)
2. Average score of remote vs non-remote jobs. (`groupby("remote")`)
3. Top 10 `backend` jobs with score >= 75, showing title, company, url.
4. Which companies have more than one posting? (`groupby("company").size()`)
5. Add a column `india` that is True when `location` contains "India" (`.str.contains`).
6. Save only unapplied strong jobs to `strong.csv`.

## Cheat sheet
```python
import pandas as pd
df = pd.read_csv("out/jobs.csv")
df.head(); df.info(); df.describe()
df[df.status == "new"]                       # filter
df.sort_values("score", ascending=False)     # sort
df["track"].value_counts()                   # counts
df.groupby("track")["score"].agg(["count","mean","max"])
df["india"] = df["location"].str.contains("India", case=False, na=False)
pd.crosstab(df.track, df.status)             # pivot counts
df.to_csv("out.csv", index=False)
```
Docs: https://pandas.pydata.org/docs/user_guide/10min.html ("10 minutes to pandas").
