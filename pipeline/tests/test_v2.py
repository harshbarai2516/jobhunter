"""Offline tests for ats, tailor, apply_kit, the no-argument guide and the pandas tour."""
import contextlib
import copy
import io
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PIPE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPE))

import apply_kit  # noqa: E402
import ats  # noqa: E402
import jobhunt  # noqa: E402
import learn_pandas  # noqa: E402
import tailor  # noqa: E402

CFG = yaml.safe_load((PIPE / "config.yaml").read_text())
FACTS = yaml.safe_load((PIPE.parent / "facts.yaml").read_text())
JOB = {"title": "Backend Engineer (Node.js)", "company": "Acme AI", "location": "Remote India",
       "description": "Required: Node.js, Express, REST APIs, SQL, Docker. Nice to have: Redis, GraphQL. "
                      "0-2 years experience. You will build APIs and LLM features."}


def resume(text):
    return {"text": text, "lines": text.splitlines(), "tables": 0, "images": 0, "headings": ["Skills", "Education", "Projects"]}


class Ats(unittest.TestCase):
    def test_placeholders_earn_nothing(self):
        t = ats.keyword_percent("Skills: [[Node.js Express Docker]]", JOB, CFG)
        self.assertEqual(t, 0)

    def test_real_keywords_score(self):
        t = ats.keyword_percent("Skills: Node.js, Express, REST APIs, SQL, Docker", JOB, CFG)
        self.assertGreater(t, 50)

    def test_node_js_is_not_js(self):
        job = dict(JOB, title="Software Engineer", description="Required: JavaScript.")
        self.assertEqual(ats.keyword_percent("Built servers in Node.js", job, CFG), 0)


class Kit(unittest.TestCase):
    def test_answers_filled(self):
        bank = apply_kit.load_bank()
        md = apply_kit.answers_markdown(bank, FACTS)
        self.assertIn("Harsh", md)
        self.assertNotIn("{name}", md)

    def test_closest_matches_reworded_question(self):
        bank = apply_kit.load_bank()
        key, score = apply_kit.closest("Why do you want to work here?", bank)
        self.assertEqual(key, "why_this_role")
        self.assertIsNone(apply_kit.closest("zzzz qqqq", bank)[0])

    def test_cover_letter_has_company(self):
        txt = apply_kit.cover_letter(JOB, "backend", FACTS, apply_kit.load_bank())
        self.assertIn("Acme AI", txt)
        self.assertNotIn("{company}", txt)


class Tailor(unittest.TestCase):
    def test_tailor_builds_docx_without_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            r = tailor.tailor(JOB, CFG, FACTS, out_dir=Path(d))
            self.assertTrue(r["path"].exists())
            rel = [c for c in r["changes"] if "Relevant to this role" in c]
            for c in rel:
                items = [x.strip().lower() for x in c.split(":", 1)[1].rstrip(".").split(",")]
                self.assertEqual(len(items), len(set(items)))

    def test_true_skill_in_bank_raises_score_and_nothing_invented(self):
        facts = copy.deepcopy(FACTS)
        facts["skills_bank"] = list(facts.get("skills_bank") or []) + ["Docker"]
        with tempfile.TemporaryDirectory() as d:
            base = tailor.tailor(JOB, CFG, FACTS, out_dir=Path(d))
            more = tailor.tailor(JOB, CFG, facts, out_dir=Path(d))
        self.assertGreater(more["after"]["score"], base["after"]["score"])
        missing = set(base["still_missing"]["term"])
        self.assertIn("docker", missing)          # honest: not claimed without being in facts
        self.assertNotIn("docker", set(more["still_missing"]["term"]))

    def test_split_top(self):
        self.assertEqual(tailor.split_top("a, b (c, d), [[x, y]], e"), ["a", "b (c, d)", "[[x, y]]", "e"])


class Cli(unittest.TestCase):
    def test_no_command_prints_guide(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            jobhunt.main([])
        self.assertIn("EVERY MORNING", buf.getvalue())

    def test_pandas_tour_runs(self):
        lines = []
        n = learn_pandas.run(out=lines.append)
        self.assertEqual(n, len(learn_pandas.STEPS))
        (PIPE.parent / "out" / "learn_demo.csv").unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
