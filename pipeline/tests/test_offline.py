"""Offline tests: no network. Run:  python -m unittest discover -s pipeline/tests -v

Parsers are tested against small fixtures shaped like each provider's documented
response, so a format change shows up here instead of silently returning nothing.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
PIPE = HERE.parent
sys.path.insert(0, str(PIPE))

import yaml  # noqa: E402

import ai  # noqa: E402
import jobhunt  # noqa: E402
import sources  # noqa: E402

CFG = yaml.safe_load((PIPE / "config.yaml").read_text())
FACTS = yaml.safe_load((PIPE.parent / "facts.yaml").read_text())


class FakeResp:
    def __init__(self, data):
        self._d = data

    def json(self):
        return self._d

    def raise_for_status(self):
        pass


def J(title, desc, loc="Remote", remote=True, company="Acme"):
    return sources.job("t", title.replace(" ", "-"), title, company, loc, "http://x", desc, "", remote)


class Parsers(unittest.TestCase):
    def test_remotive(self):
        data = {"jobs": [{"id": 1, "title": "Node Dev", "company_name": "A", "url": "u", "description": "<p>Express &amp; SQL</p>",
                          "candidate_required_location": "Worldwide", "publication_date": "2026-10-01"}]}
        with mock.patch.object(sources, "_get", return_value=FakeResp(data)):
            out = sources.remotive()
        self.assertEqual(out[0]["id"], "remotive:1")
        self.assertIn("Express & SQL", out[0]["description"])

    def test_remoteok_skips_legal_notice(self):
        data = [{"legal": "notice"}, {"id": "5", "position": "React Dev", "company": "B", "url": "u", "tags": ["react"], "description": "d"}]
        with mock.patch.object(sources, "_get", return_value=FakeResp(data)):
            out = sources.remoteok()
        self.assertEqual(len(out), 1)
        self.assertIn("react", out[0]["description"])

    def test_greenhouse_lever_ashby(self):
        gh = {"jobs": [{"id": 9, "title": "SWE", "absolute_url": "u", "location": {"name": "Bengaluru"}, "content": "&lt;p&gt;Python&lt;/p&gt;"}]}
        with mock.patch.object(sources, "_get", return_value=FakeResp(gh)):
            self.assertIn("Python", sources.greenhouse("co")[0]["description"])
        lv = [{"id": "a", "text": "SDE", "hostedUrl": "u", "categories": {"location": "Remote"}, "descriptionPlain": "Node"}]
        with mock.patch.object(sources, "_get", return_value=FakeResp(lv)):
            self.assertEqual(sources.lever("co")[0]["location"], "Remote")
        ab = {"jobs": [{"id": "z", "title": "Eng", "location": "India", "jobUrl": "u", "descriptionPlain": "SQL", "isRemote": True}]}
        with mock.patch.object(sources, "_get", return_value=FakeResp(ab)):
            self.assertTrue(sources.ashby("co")[0]["remote"])

    def test_one_failing_source_does_not_stop_the_run(self):
        logs = []
        ok = [J("Node Dev", "node.js express")]
        with mock.patch.dict(sources.AGGREGATORS, {"a": lambda: 1 / 0, "b": lambda: ok}, clear=True):
            out = sources.fetch_all({}, log=logs.append)
        self.assertEqual(len(out), 1)
        self.assertTrue(any("skipped" in line for line in logs))


class Scoring(unittest.TestCase):
    def test_good_backend_job_scores_high(self):
        j = J("Backend Engineer (Node.js)", "We use Node.js, Express, Prisma and PostgreSQL REST APIs. 0-2 years experience.")
        s = jobhunt.score_job(j, CFG)
        self.assertEqual(s["track"], "backend")
        self.assertGreaterEqual(s["score"], 70, s)

    def test_senior_and_years_are_penalised(self):
        j = J("Senior Backend Engineer", "Node.js Express SQL. 8+ years of experience required.")
        self.assertLess(jobhunt.score_job(j, CFG)["score"], 35)

    def test_us_only_is_excluded(self):
        j = J("Backend Engineer", "Node.js Express SQL. US only, must be located in the US.", loc="Remote (US only)")
        s = jobhunt.score_job(j, CFG)
        self.assertEqual(s["score"], 0)

    def test_india_onsite_is_accepted(self):
        j = J("Full Stack Developer", "Next.js React TypeScript Node.js. 1-3 years experience.", loc="Pune, India", remote=False)
        s = jobhunt.score_job(j, CFG)
        self.assertEqual(s["track"], "fullstack")
        self.assertGreaterEqual(s["score"], 60, s)

    def test_data_job_routes_to_data_track(self):
        j = J("Data Analyst", "Python, SQL, pandas, dashboards, statistics. Freshers welcome.", loc="Hyderabad", remote=False)
        self.assertEqual(jobhunt.score_job(j, CFG)["track"], "data")

    def test_required_years(self):
        self.assertEqual(jobhunt.required_years("minimum 5 years of experience in sales"), 5)
        self.assertEqual(jobhunt.required_years("we are 10 years old company"), 0)


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.con = jobhunt.connect(Path(self.tmp.name) / "t.db")

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def add(self, j):
        self.con.execute("INSERT OR IGNORE INTO jobs (uid,source,title,company,location,url,description,posted,remote,first_seen)"
                         " VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (j["id"], j["source"], j["title"], j["company"], j["location"], j["url"], j["description"], j["posted"], int(j["remote"]), "2026-10-09"))

    def test_dedupe_rank_queue_mark(self):
        a = J("Backend Engineer", "Node.js Express Prisma PostgreSQL REST. 0-2 years experience.")
        self.add(a); self.add(a)  # same uid twice
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0], 1)
        jobhunt.rank(self.con, CFG, everything=False)
        text, shown = jobhunt.build_queue(self.con, CFG, FACTS, top=5, min_score=30, track=None, use_ai=False)
        self.assertEqual(shown, 1)
        self.assertIn("Backend Engineer", text)
        self.assertIn("Harsh_Barai_Backend_Engineer.docx", text)
        args = mock.Mock(n=1, status="applied", note=None)
        jobhunt.cmd_mark(args, CFG, FACTS, self.con)
        row = self.con.execute("SELECT status, applied_at, followup_at FROM jobs").fetchone()
        self.assertEqual(row["status"], "applied")
        self.assertTrue(row["followup_at"] > row["applied_at"])
        _, shown = jobhunt.build_queue(self.con, CFG, FACTS, top=5, min_score=30, track=None, use_ai=False)
        self.assertEqual(shown, 0)  # applied jobs leave the queue


class Drafts(unittest.TestCase):
    def test_template_draft_uses_only_facts_and_flags_the_gap(self):
        d = ai.template_draft(J("Backend Engineer", "x"), "backend", FACTS)
        self.assertIn("Harsh", d["email_body"])
        self.assertIn("[[", d["email_body"])  # the personal line the user must write
        self.assertLessEqual(len(d["linkedin_note"]), 290)


if __name__ == "__main__":
    unittest.main()
