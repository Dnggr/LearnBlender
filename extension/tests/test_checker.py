import json
import unittest
from pathlib import Path
from unittest import mock

import bmesh
import bpy
from mathutils import Matrix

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

    def test_real_lesson_backrest_on_a_short_side(self):
        for turn in (0, 0.6, 1.5, 2.2):
            with self.subTest(turn):
                scenes.reset()
                scenes.make_bench(backrest="short side", rotation_z=turn)
                self.assert_only_failure("top_coverage", "The highest part runs along a short side, not along a long one")

    def test_real_lesson_low_backrest(self):
        # 0.06 typed in place of 0.6.
        scenes.make_bench(height=0.06)
        self.assert_only_failure("top_coverage", "The highest part rises only 0.06 m, needs at least 0.48 m")

    def test_real_lesson_four_posts_are_no_backrest(self):
        for turn in (0, 0.6):
            scenes.reset()
            scenes.make_bench(backrest="four posts", rotation_z=turn)
            self.assert_only_failure(
                "top_coverage",
                "The highest part is only 0.15 m long, and the long side is 2.00 m. It must be in one piece and at least half as long",
            )

    def test_real_lesson_short_legs(self):
        scenes.make_bench(leg_length=0.07)
        self.assert_only_failure("ground_contacts", "The legs are only 0.07 m long, needs at least 0.56 m")

    def test_real_lesson_lengths_near_those_of_the_text_pass(self):
        for legs, back in ((0.57, 0.49), (0.85, 0.75)):
            scenes.reset()
            scenes.make_bench(leg_length=legs, height=back)
            self.assertEqual(checker.summarize(self.run_checks()), (6, 6))

    def test_turned_with_the_rotation_applied(self):
        for turn in (0.3, 0.8, 1.2):
            for backrest, passed in (("edge", 6), ("middle", 6), ("four posts", 5)):
                scenes.reset()
                scenes.make_bench(backrest=backrest)
                bpy.context.scene.objects["Bench"].data.transform(Matrix.Rotation(turn, 4, "Z"))
                self.assertEqual(checker.summarize(self.run_checks()), (passed, 6), (turn, backrest))

    def test_wall_with_a_hole(self):
        lesson = json.loads(LESSON_FILE.with_name("2-05-loop-cut.json").read_text(encoding="utf-8"))
        wall = scenes.make_box(size=(1.4, 0.2, 0.9), name="Wall")
        check = [check for check in lesson["checks"] if check["rule"] == "no_holes"]
        self.assertTrue(self.run_checks(check)[0]["ok"])
        mesh = bmesh.new()
        mesh.from_mesh(wall.data)
        bmesh.ops.delete(mesh, geom=[max(mesh.faces, key=lambda face: face.calc_center_median().z)], context="FACES_ONLY")
        mesh.to_mesh(wall.data)
        mesh.free()
        self.assertEqual(self.run_checks(check)[0]["detail"], "The surface has a hole or a gap in it")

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
