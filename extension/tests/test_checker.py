import json
import unittest
from pathlib import Path

import bpy

import scenes
from blearn import checker

LESSON_FILE = Path(__file__).resolve().parents[2] / "lessons" / "2-03-extrude.json"


class CheckerTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.lesson = json.loads(LESSON_FILE.read_text(encoding="utf-8"))

    def run_checks(self, checks=None):
        lesson = self.lesson if checks is None else {"checks": checks}
        return checker.run_checks(bpy.context, lesson)

    def test_run_checks_real_lesson_passes(self):
        scenes.make_table()
        results = self.run_checks()
        self.assertEqual(checker.summarize(results), (4, 4))
        self.assertEqual([r["detail"] for r in results], [""] * 4)

    def test_run_checks_three_legs(self):
        scenes.make_table(legs=3)
        results = self.run_checks()
        self.assertEqual(checker.summarize(results), (3, 4))
        self.assertEqual(
            results[-1],
            {
                "rule": "ground_contacts",
                "label": "Touches the floor in 4 places",
                "ok": False,
                "detail": "Touches the floor in 3 places, needs 4",
                "hint": self.lesson["checks"][-1]["hint"],
            },
        )

    def test_run_checks_unknown_rule(self):
        results = self.run_checks([{"rule": "x", "label": "New check"}])
        self.assertEqual(
            results,
            [
                {
                    "rule": "x",
                    "label": "New check",
                    "ok": False,
                    "detail": 'This lesson needs a newer Blearn extension (unknown check "x")',
                    "hint": "",
                }
            ],
        )

    def test_run_checks_rule_that_raises_does_not_stop_the_rest(self):
        scenes.make_table()
        checks = self.lesson["checks"]
        checks[1]["nonsense"] = 1
        results = self.run_checks(checks)
        self.assertEqual([r["ok"] for r in results], [True, False, True, True])
        self.assertRegex(results[1]["detail"], r"^This check could not run: .*nonsense")

    def test_results_keep_lesson_order_and_labels(self):
        results = self.run_checks()
        for key in ("rule", "label"):
            self.assertEqual(
                [r[key] for r in results], [c[key] for c in self.lesson["checks"]]
            )
        self.assertEqual(checker.summarize(results), (0, 4))
