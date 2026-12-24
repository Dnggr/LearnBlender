import json
import unittest
from pathlib import Path
from unittest import mock

import bpy

import blearn
import scenes
from blearn import lessons, result_link, ui

ROOT = Path(__file__).resolve().parents[2]
LESSON_ID = "2-03-extrude"
CLASS_NAMES = (
    "BLEARN_OT_check",
    "BLEARN_OT_load_starter",
    "BLEARN_OT_send_to_site",
    "BLEARN_PT_lesson",
)


class LayoutRecorder:
    """Stands in for a UILayout and records what the panel draws."""

    def __init__(self):
        self.labels = []
        self.operators = []

    def _child(self, **_options):
        return self

    row = column = box = _child

    def label(self, text="", icon="NONE"):
        self.labels.append((text, icon))

    def prop(self, *_args, **_options):
        pass

    def separator(self, **_options):
        pass

    def operator(self, idname, **_options):
        self.operators.append(idname)


class AddonTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        blearn.register()
        self.addCleanup(blearn.unregister)

    def report_of(self, operator):
        """Run an operator's execute() directly and return its one message.

        Blender's own report() only prints, so a stand-in operator collects it.
        """
        fake = mock.Mock()
        self.assertEqual(operator.execute(fake, bpy.context), {"FINISHED"})
        fake.report.assert_called_once()
        kind, text = fake.report.call_args.args
        self.assertEqual(kind, {"INFO"})
        return text

    def draw_panel(self):
        layout = LayoutRecorder()
        ui.BLEARN_PT_lesson.draw(mock.Mock(layout=layout), bpy.context)
        return layout

    def test_register_unregister_twice_is_clean(self):
        for _ in range(2):
            blearn.unregister()
            for name in CLASS_NAMES:
                self.assertFalse(hasattr(bpy.types, name), name)
            self.assertFalse(hasattr(bpy.types.WindowManager, "blearn_lesson"))
            blearn.register()
            for name in CLASS_NAMES:
                self.assertTrue(hasattr(bpy.types, name), name)
            self.assertTrue(hasattr(bpy.types.WindowManager, "blearn_lesson"))

    def test_lesson_enum_lists_bundled_lessons(self):
        prop = bpy.types.WindowManager.bl_rna.properties["blearn_lesson"]
        ids = [item.identifier for item in prop.enum_items]
        self.assertIn(LESSON_ID, ids)
        self.assertEqual(ids, [lesson["id"] for lesson in lessons.all_lessons()])

    def test_check_three_legged_table(self):
        scenes.make_table(legs=3)
        self.assertEqual(bpy.ops.blearn.check(), {"FINISHED"})
        last = ui.last_results()
        self.assertEqual(last["lesson_id"], LESSON_ID)
        self.assertEqual([r["ok"] for r in last["results"]], [True, True, True, False])
        failed = last["results"][-1]
        self.assertEqual(failed["detail"], "Touches the floor in 3 places, needs 4")
        self.assertIn("Did you extrude every leg?", failed["hint"])

    def test_check_correct_table(self):
        scenes.make_table()
        bpy.ops.blearn.check()
        self.assertEqual([r["ok"] for r in ui.last_results()["results"]], [True] * 4)
        self.assertEqual(self.report_of(ui.BLEARN_OT_check), "4 / 4 checks passed")

    def test_check_from_edit_mode_keeps_mode(self):
        table = scenes.make_table()
        other = scenes.make_table(name="Other")
        table.select_set(True)
        other.select_set(False)
        bpy.context.view_layer.objects.active = table
        bpy.ops.object.mode_set(mode="EDIT")
        self.addCleanup(lambda: bpy.ops.object.mode_set(mode="OBJECT"))

        bpy.ops.blearn.check()

        self.assertEqual([r["ok"] for r in ui.last_results()["results"]], [True] * 4)
        self.assertEqual(bpy.context.mode, "EDIT_MESH")
        self.assertEqual(bpy.context.view_layer.objects.active, table)
        self.assertEqual(bpy.context.selected_objects, [table])

    def test_load_starter_adds_slab(self):
        table = scenes.make_table()
        table.select_set(True)
        self.assertEqual(bpy.ops.blearn.load_starter(), {"FINISHED"})
        slab = bpy.data.objects["Slab"]
        self.assertIn(slab, list(bpy.context.collection.objects))
        self.assertEqual(bpy.context.selected_objects, [slab])
        self.assertEqual(bpy.context.view_layer.objects.active, slab)
        self.assertEqual(tuple(slab.scale), (1, 1, 1))
        self.assertIsNone(slab.library)

    def test_load_starter_twice_reports_rename(self):
        load = ui.BLEARN_OT_load_starter
        self.assertEqual(self.report_of(load), 'Added "Slab"')
        self.assertEqual(
            self.report_of(load),
            'Added "Slab.001" (the name "Slab" was already taken)',
        )
        self.assertEqual(
            {o.name for o in bpy.context.scene.objects}, {"Slab", "Slab.001"}
        )
        self.assertEqual(
            bpy.context.selected_objects, [bpy.data.objects["Slab.001"]]
        )

    def test_load_starter_from_edit_mode(self):
        table = scenes.make_table()
        bpy.context.view_layer.objects.active = table
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.blearn.load_starter()
        self.assertEqual(bpy.context.mode, "OBJECT")
        self.assertEqual(bpy.context.selected_objects, [bpy.data.objects["Slab"]])

    def test_send_url_for_last_results(self):
        scenes.make_table(legs=3)
        bpy.ops.blearn.check()
        # wm.url_open calls webbrowser.open, so this catches the real URL.
        with (
            mock.patch("webbrowser.open") as browser,
            mock.patch("time.time", return_value=1766563200.9),
        ):
            self.assertEqual(bpy.ops.blearn.send_to_site(), {"FINISHED"})
        payload = {
            "v": 1,
            "lesson": LESSON_ID,
            "passed": 3,
            "total": 4,
            "checks": [1, 1, 1, 0],
            "ext": "0.1.0",
            "blender": ".".join(map(str, bpy.app.version)),
            "at": 1766563200,
        }
        browser.assert_called_once_with(
            result_link.result_url(lessons.site_url(), payload)
        )

    def test_send_is_disabled_before_check(self):
        self.assertFalse(bpy.ops.blearn.send_to_site.poll())
        bpy.ops.blearn.check()
        self.assertTrue(bpy.ops.blearn.send_to_site.poll())

    def test_changing_lesson_clears_results(self):
        blearn.unregister()
        lesson = lessons.get_lesson(LESSON_ID)
        both = [lesson, {**lesson, "id": "2-04-other", "order": 4}]
        with mock.patch.object(lessons, "all_lessons", return_value=both):
            blearn.register()
            wm = bpy.context.window_manager
            wm.blearn_lesson = LESSON_ID
            bpy.ops.blearn.check()
            wm.blearn_lesson = LESSON_ID  # picking the same lesson keeps them
            self.assertIsNotNone(ui.last_results())
            wm.blearn_lesson = "2-04-other"
            self.assertIsNone(ui.last_results())
            self.assertFalse(bpy.ops.blearn.send_to_site.poll())
            wm.blearn_lesson = LESSON_ID

    def test_site_url_preference_wins_over_config(self):
        self.assertEqual(lessons.site_url(), "http://localhost:3000")
        addon = bpy.context.preferences.addons.new()
        self.addCleanup(bpy.context.preferences.addons.remove, addon)
        addon.module = "blearn"
        self.assertEqual(lessons.site_url(), "http://localhost:3000")
        addon.preferences.site_url = " https://example.com/ "
        self.assertEqual(lessons.site_url(), "https://example.com")

    def test_panel_before_check(self):
        layout = self.draw_panel()
        self.assertIn(("Lesson 2-03  Extrude: build a table", "NONE"), layout.labels)
        self.assertEqual(
            layout.operators,
            ["blearn.load_starter", "blearn.check", "blearn.send_to_site"],
        )

    def test_panel_shows_detail_then_hint_under_failed_check(self):
        scenes.make_table(legs=3)
        bpy.ops.blearn.check()
        labels = self.draw_panel().labels
        texts = [text for text, _icon in labels]
        self.assertIn("3 / 4", texts)
        checks = lessons.get_lesson(LESSON_ID)["checks"]
        self.assertEqual(
            [icon for text, icon in labels if text in {c["label"] for c in checks}],
            ["CHECKMARK"] * 3 + ["ERROR"],
        )
        failed = texts.index("Touches the floor in 4 places")
        self.assertEqual(
            " ".join(texts[failed + 1 :]),
            f"Touches the floor in 3 places, needs 4 {checks[-1]['hint']}",
        )

    def test_bundled_lessons_match_source(self):
        name = f"{LESSON_ID}.json"
        source = json.loads((ROOT / "lessons" / name).read_text(encoding="utf-8"))
        bundled = ROOT / "extension" / "blearn" / "lessons" / name
        self.assertEqual(json.loads(bundled.read_text(encoding="utf-8")), source)
        self.assertEqual(lessons.get_lesson(LESSON_ID), source)
        self.assertIsNone(lessons.get_lesson("nope"))
