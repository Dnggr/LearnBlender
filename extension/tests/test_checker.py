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
        self.assertEqual([r["hint"] for r in results], [""] * 4)

    def test_run_checks_three_legs(self):
        scenes.make_table(legs=3)
        results = self.run_checks()
        self.assertEqual(checker.summarize(results), (3, 4))
        self.assertEqual(
            results[-1],
            {
                "rule": "ground_contacts",
                "label": "Rests on 4 feet of equal length",
                "ok": False,
                "detail": "Rests on 3 places, needs 4",
                "hint": self.lesson["checks"][-1]["hint"],
            },
        )

    def test_correct_table_with_the_wrong_name_gets_only_the_rename_hint(self):
        scenes.make_table(name="Slab")
        results = self.run_checks()
        self.assertEqual(checker.summarize(results), (0, 4))
        self.assertIn("F2", results[0]["hint"])
        self.assertEqual([r["hint"] for r in results[1:]], [""] * 3)

    def test_non_mesh_gets_no_hints(self):
        scenes.add_object("Table")
        results = self.run_checks()
        self.assertEqual([r["ok"] for r in results], [True, False, False, False])
        self.assertEqual([r["hint"] for r in results], [""] * 4)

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
