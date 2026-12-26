import json
import unittest
from pathlib import Path
from unittest import mock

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

    def assert_only_failure(self, rule, detail):
        """Every check passes but one, which shows the lesson's own hint."""
        results = self.run_checks()
        self.assertEqual(checker.summarize(results), (5, 6))
        check = next(c for c in self.lesson["checks"] if c["rule"] == rule)
        self.assertTrue(check["hint"])
        self.assertEqual(
            [r for r in results if not r["ok"]],
            [
                {
                    "rule": rule,
                    "label": check["label"],
                    "ok": False,
                    "detail": detail,
                    "hint": check["hint"],
                    "has_place": True,
                }
            ],
        )

    def test_real_lesson_bench_passes(self):
        scenes.make_bench()
        results = self.run_checks()
        self.assertEqual(checker.summarize(results), (6, 6))
        self.assertEqual([r["detail"] for r in results], [""] * 6)
        self.assertEqual([r["hint"] for r in results], [""] * 6)

    def test_real_lesson_other_benches_pass(self):
        for options in (
            {"backrest": "middle"},
            {"backrest": "edge and side"},
            {"location": (3, -2, 1.5), "rotation_z": 0.6},
        ):
            with self.subTest(options):
                scenes.reset()
                scenes.make_bench(**options)
                self.assertEqual(checker.summarize(self.run_checks()), (6, 6))

    def test_real_lesson_three_legged_bench(self):
        scenes.make_bench(legs=3)
        self.assert_only_failure("ground_contacts", "Rests on 3 places, needs 4")

    def test_real_lesson_table_renamed_bench(self):
        scenes.make_table(name="Bench")
        self.assert_only_failure(
            "top_coverage",
            "The highest part covers 100% of the object seen from above, needs 20% or less",
        )

    def test_real_lesson_both_edges_raised(self):
        for turn in (0, 0.6, 1.5, 2.2):
            with self.subTest(turn):
                scenes.reset()
                scenes.make_bench(backrest="both edges", rotation_z=turn)
                self.assert_only_failure(
                    "top_coverage",
                    "The highest part covers 25% of the object seen from above, needs 20% or less",
                )

    def test_correct_bench_with_the_wrong_name_gets_only_the_rename_hint(self):
        scenes.make_bench(name="Slab")
        results = self.run_checks()
        self.assertEqual(checker.summarize(results), (0, 6))
        self.assertIn("F2", results[0]["hint"])
        self.assertEqual([r["hint"] for r in results[1:]], [""] * 5)

    def test_non_mesh_gets_no_hints(self):
        scenes.add_object("Bench")
        results = self.run_checks()
        self.assertEqual([r["ok"] for r in results], [True] + [False] * 5)
        self.assertEqual([r["hint"] for r in results], [""] * 6)

    def test_a_check_on_several_names_gets_no_hint_while_one_is_missing(self):
        checks = [{"rule": "nothing_else", "label": "Only these", "names": ["Bench", "Seat"], "hint": "Delete it."}]
        scenes.make_bench()
        scenes.make_table(name="Cube")
        result = self.run_checks(checks)[0]
        self.assertEqual((result["detail"], result["hint"]), ('No object named "Seat" in this scene', ""))
        bpy.context.scene.objects["Cube"].name = "Seat"
        scenes.make_table(name="Left over")
        result = self.run_checks(checks)[0]
        self.assertEqual((result["detail"], result["hint"]), ('"Left over" does not belong here', "Delete it."))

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
                    "has_place": False,
                }
            ],
        )

    def test_run_checks_rule_that_raises_does_not_stop_the_rest(self):
        scenes.make_bench()
        checks = self.lesson["checks"]
        checks[1]["nonsense"] = 1
        results = self.run_checks(checks)
        self.assertEqual([r["ok"] for r in results], [True, False, True, True, True, True])
        self.assertRegex(results[1]["detail"], r"^This check could not run: .*nonsense")

    def test_an_error_beside_a_rule_does_not_stop_the_check(self):
        """What looks for the place of a problem or for its advice can fail as a rule can."""
        scenes.make_bench(legs=3)
        for name in ("place_of", "nothing_to_judge"):
            with self.subTest(name), mock.patch.object(checker, name, side_effect=ReferenceError("gone")):
                results = self.run_checks()
                self.assertEqual([r["ok"] for r in results], [True, True, True, False, True, True])
                self.assertEqual((results[3]["detail"], results[3]["has_place"]), ("Rests on 3 places, needs 4", name != "place_of"))
                self.assertEqual(results[3]["hint"], self.lesson["checks"][3]["hint"])

    def test_results_keep_lesson_order_and_labels(self):
        results = self.run_checks()
        for key in ("rule", "label"):
            self.assertEqual(
                [r[key] for r in results], [c[key] for c in self.lesson["checks"]]
            )
        self.assertEqual(checker.summarize(results), (0, 6))
