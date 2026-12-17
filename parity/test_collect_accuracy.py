"""Scoring rules of collect_accuracy.py.

    python -m unittest parity/test_collect_accuracy.py
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_accuracy import PARITY_TASKS, accuracy_of, mean_accuracy  # noqa: E402

# (matched, asked) per task in parity run 3, in PARITY_TASKS order. Harbor matched fewer answers
# in total but scores higher, because each workbook has one vote: a regression to pooled answers
# would flip the order.
RUN3_ORIGINAL = ((75, 75), (13, 15), (16, 35), (28, 30), (48, 100), (25, 25), (0, 35), (20, 20), (100, 100), (23, 45))
RUN3_HARBOR = ((75, 75), (15, 15), (16, 35), (25, 30), (44, 100), (25, 25), (35, 35), (20, 20), (67, 100), (23, 45))


def check(matched: int, asked: int) -> dict:
    return {"status": "ok", "n_match": matched, "n_questions": asked, "fraction_correct": matched / asked}


class Weighting(unittest.TestCase):
    def test_each_workbook_has_one_vote(self):
        self.assertEqual(len(RUN3_ORIGINAL), len(PARITY_TASKS))
        self.assertEqual(len(RUN3_HARBOR), len(PARITY_TASKS))
        self.assertEqual(sum(m for m, _ in RUN3_ORIGINAL), 348)
        self.assertEqual(sum(m for m, _ in RUN3_HARBOR), 345)
        original = mean_accuracy([accuracy_of(check(*c)) for c in RUN3_ORIGINAL])
        harbor = mean_accuracy([accuracy_of(check(*c)) for c in RUN3_HARBOR])
        self.assertAlmostEqual(original, 0.7248, places=4)
        self.assertAlmostEqual(harbor, 0.7912, places=4)


class Failures(unittest.TestCase):
    def test_attempt_without_answers_scores_zero(self):
        self.assertEqual(accuracy_of({"status": "answers_not_found", "side": "attempt"}), 0.0)
        self.assertEqual(accuracy_of(check(0, 35)), 0.0)

    def test_golden_failure_is_not_a_score(self):
        self.assertIsNone(accuracy_of({"status": "convention_not_found", "side": "golden"}))

    def test_crash_is_not_a_score(self):
        self.assertIsNone(accuracy_of({"status": "error", "error": "boom"}))


if __name__ == "__main__":
    unittest.main()
