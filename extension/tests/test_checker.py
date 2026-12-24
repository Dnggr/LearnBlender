import json
import unittest
from pathlib import Path

import bmesh
import bpy

import scenes
from blearn import checker, lessons

LESSON_FILE = Path(__file__).resolve().parents[2] / "lessons" / "2-03-extrude.json"



def scene_state():
    """Everything in the scene that a check could change by mistake, in a form to compare."""
    objects = {}
    for obj in bpy.data.objects:
        state = [obj.type, obj.mode, obj.select_get(), [tuple(row) for row in obj.matrix_world]]
        state.append([(mod.name, mod.type) for mod in obj.modifiers])
        if obj.type == "MESH":
            editing = obj.mode == "EDIT"
            bm = bmesh.from_edit_mesh(obj.data) if editing else bmesh.new()
            if not editing:
                bm.from_mesh(obj.data)
            state.append([(tuple(v.co), v.select, v.hide) for v in bm.verts])
            state.append([(tuple(v.index for v in e.verts), e.select, e.hide) for e in bm.edges])
            state.append([(tuple(v.index for v in f.verts), f.select, f.hide) for f in bm.faces])
            if not editing:
                bm.free()
        objects[obj.name] = state
    active = bpy.context.view_layer.objects.active
    data = [len(kind) for kind in (bpy.data.meshes, bpy.data.curves, bpy.data.materials)]
    return objects, active.name if active else None, data, bpy.context.mode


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
        self.assertEqual(checker.summarize(results), (4, 5))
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
                }
            ],
        )

    def test_real_lesson_bench_passes(self):
        scenes.make_bench()
        results = self.run_checks()
        self.assertEqual(checker.summarize(results), (5, 5))
        self.assertEqual([r["detail"] for r in results], [""] * 5)
        self.assertEqual([r["hint"] for r in results], [""] * 5)

    def test_real_lesson_other_benches_pass(self):
        for options in (
            {"backrest": "middle"},
            {"backrest": "edge and side"},
            {"location": (3, -2, 1.5), "rotation_z": 0.6},
        ):
            with self.subTest(options):
                scenes.reset()
                scenes.make_bench(**options)
                self.assertEqual(checker.summarize(self.run_checks()), (5, 5))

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
        self.assertEqual(checker.summarize(results), (0, 5))
        self.assertIn("F2", results[0]["hint"])
        self.assertEqual([r["hint"] for r in results[1:]], [""] * 4)

    def test_non_mesh_gets_no_hints(self):
        scenes.add_object("Bench")
        results = self.run_checks()
        self.assertEqual([r["ok"] for r in results], [True] + [False] * 4)
        self.assertEqual([r["hint"] for r in results], [""] * 5)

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
        scenes.make_bench()
        checks = self.lesson["checks"]
        checks[1]["nonsense"] = 1
        results = self.run_checks(checks)
        self.assertEqual([r["ok"] for r in results], [True, False, True, True, True])
        self.assertRegex(results[1]["detail"], r"^This check could not run: .*nonsense")

    def test_no_check_changes_the_scene(self):
        """Every rule of every lesson, in both modes, on a mesh with every kind of selection."""
        checks = [check for lesson in lessons.all_lessons() for check in lesson["checks"]]
        for mode in ("OBJECT", "EDIT"):
            for select_mode in (
                (True, False, False),
                (False, True, False),
                (False, False, True),
            ):
                with self.subTest(mode=mode, select_mode=select_mode):
                    scenes.reset()
                    bench = scenes.make_bench()
                    bench.modifiers.new("Bevel", "BEVEL")
                    line = scenes.add_object("Line", bpy.data.curves.new("Line", "CURVE"))
                    bpy.context.view_layer.objects.active = bench
                    bpy.context.tool_settings.mesh_select_mode = select_mode
                    bpy.ops.object.mode_set(mode="EDIT")
                    bm = bmesh.from_edit_mesh(bench.data)
                    kind = (bm.verts, bm.edges, bm.faces)[select_mode.index(True)]
                    kind.ensure_lookup_table()
                    for part in kind:
                        part.select_set(part.index % 3 == 0)
                    bm.select_flush_mode()
                    bmesh.update_edit_mesh(bench.data)
                    bpy.ops.object.mode_set(mode=mode)
                    before = scene_state()
                    for name in ("Bench", "Line", "Missing"):
                        self.run_checks([{**check, "name": name} for check in checks])
                    self.assertEqual(scene_state(), before)
                    self.assertEqual(line.type, "CURVE")

    def test_results_keep_lesson_order_and_labels(self):
        results = self.run_checks()
        for key in ("rule", "label"):
            self.assertEqual(
                [r[key] for r in results], [c[key] for c in self.lesson["checks"]]
            )
        self.assertEqual(checker.summarize(results), (0, 5))
