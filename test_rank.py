import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from evidence import Answer, vectorize
from rank import choose, evaluate, load_batch
from report import render


class ReviewTest(unittest.TestCase):
    def setUp(self):
        self.rows = [Answer(str(i), sid, "When?", ("The gate opens at 10.",), answer)
                     for i, (sid, answer) in enumerate([
                         ("a", "It opens at 11."), ("a", "It opens at 10."), ("b", "No clue.")])]

    def test_numeric_gap(self):
        x, hints = vectorize(self.rows)
        self.assertEqual(hints[0]["unsupported_numbers"], ["11"])
        self.assertEqual(hints[1]["unsupported_numbers"], [])
        self.assertEqual(len(x[0]), 21)

    def test_peer_isolation(self):
        x, _ = vectorize(self.rows)
        single, _ = vectorize(self.rows[-1:])
        self.assertEqual(single[0], x[-1])

    def test_budget_and_cap(self):
        self.assertEqual(choose(self.rows, [.9, .8, .1], 2, 1), [0, 2])
        self.assertEqual(choose(self.rows, [.9, .8, .1], 99), [0, 1, 2])
        with self.assertRaises(ValueError):
            choose(self.rows, [.9, .8, .1], 0)

    def test_metrics(self):
        summary = evaluate([1, 0, 0], [.9, .5, .1], self.rows, [0])
        self.assertEqual(summary["lift"], 3.0)

    def test_invalid_batch(self):
        with self.assertRaises(ValueError):
            vectorize(self.rows * 2)
        with self.assertRaises(ValueError):
            vectorize(self.rows + [Answer("x", "a", "Other?", ("a",), "ok")])

    def test_html_is_inert(self):
        self.assertNotIn("</script><img", render([{"answer": "</script><img"}]))

    def test_jsonl(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "example.jsonl"
            path.write_text(json.dumps(vars(self.rows[0])), encoding="utf8")
            self.assertEqual(load_batch(path), self.rows[:1])
