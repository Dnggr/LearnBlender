import json
import re
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import blf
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
    "BLEARN_OT_show_me",
    "BLEARN_MT_lessons",
    "BLEARN_MT_level_1",
    "BLEARN_PT_lesson",
)


class LayoutRecorder:
    """Stands in for a UILayout and records what the panel draws."""

    def __init__(self):
        self.labels = []
        self.translated = []  # the texts that Blender in another language may change
        self.operators = []
        self.buttons = []
        self.drawn = []  # both, in order

    def _child(self, **_options):
        return self

    column = box = _child

    def row(self, **_options):
        self.drawn.append("row")
        return self

    def label(self, text="", icon="NONE", translate=True):
        self.labels.append((text, icon))
        if text and translate:
            self.translated.append(text)
        self.drawn.append((text, icon))

    def prop(self, *_args, **_options):
        pass

    menu = prop

    def separator(self, **_options):
        pass

    def operator(self, idname, **_options):
        self.operators.append(idname)
        self.drawn.append(idname)
        button = SimpleNamespace()  # takes the options of the button
        if idname == "blearn.show_me":
            self.buttons.append(button)
        return button


class AddonTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        blearn.register()
        self.addCleanup(blearn.unregister)
        # These tests use the bench lesson, which is no longer the first in the list.
        bpy.context.window_manager.blearn_lesson = LESSON_ID

    def report_of(self, operator, expected="INFO"):
        """Run an operator's execute() directly and return its one message.

        Blender's own report() only prints, so a stand-in operator collects it.
        """
        fake = mock.Mock()
        self.assertEqual(operator.execute(fake, bpy.context), {"FINISHED"})
        fake.report.assert_called_once()
        kind, text = fake.report.call_args.args
        self.assertEqual(kind, {expected})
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

    def test_the_menu_of_lessons_has_a_menu_for_each_level_with_all_its_lessons(self):
        course = (ROOT / "web/src/lib/course.ts").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r'number: \d+, name: "([^"]+)"', course), list(ui.LEVELS))
        layout = mock.Mock()
        ui.BLEARN_MT_lessons.draw(mock.Mock(layout=layout), bpy.context)
        self.assertEqual([call.args for call in layout.menu.call_args_list], [(menu.bl_idname,) for menu in ui.LEVEL_MENUS])
        for menu in ui.LEVEL_MENUS:
            menu.draw(mock.Mock(layout=layout), bpy.context)
        self.assertEqual([call.args[2] for call in layout.prop_enum.call_args_list], [lesson["id"] for lesson in lessons.all_lessons()])

    def test_check_three_legged_bench(self):
        scenes.make_bench(legs=3)
        self.assertEqual(bpy.ops.blearn.check(), {"FINISHED"})
        results = ui.current_results(bpy.context)
        self.assertEqual([r["ok"] for r in results], [True, True, True, False, True, True])
        self.assertEqual(results[3]["detail"], "Rests on 3 places, needs 4")
        self.assertIn("Is only one leg missing", results[3]["hint"])

    def test_check_correct_bench(self):
        scenes.make_bench()
        bpy.ops.blearn.check()
        self.assertEqual(
            [r["ok"] for r in ui.current_results(bpy.context)], [True] * 6
        )
        self.assertEqual(self.report_of(ui.BLEARN_OT_check), "6 / 6 checks passed")

    def test_check_from_edit_mode_keeps_mode(self):
        bench = scenes.make_bench()
        other = scenes.make_table(name="Other")
        bench.select_set(True)
        other.select_set(False)
        bpy.context.view_layer.objects.active = bench
        bpy.ops.object.mode_set(mode="EDIT")
        self.addCleanup(lambda: bpy.ops.object.mode_set(mode="OBJECT"))

        bpy.ops.blearn.check()

        self.assertEqual(
            [r["ok"] for r in ui.current_results(bpy.context)], [True] * 6
        )
        self.assertEqual(bpy.context.mode, "EDIT_MESH")
        self.assertEqual(bpy.context.view_layer.objects.active, bench)
        self.assertEqual(bpy.context.selected_objects, [bench])

    def test_a_failed_check_with_a_place_has_a_button(self):
        """It stands between what is wrong and the advice, and knows only which check it is for."""
        scenes.make_bench(legs=3)
        bpy.ops.blearn.check()
        layout = LayoutRecorder()
        ui._draw_results(layout, ui.current_results(bpy.context), 9999)
        self.assertEqual(layout.operators, ["blearn.show_me"])
        self.assertEqual([vars(button) for button in layout.buttons], [{"number": 3}])
        result = ui.current_results(bpy.context)[3]
        told = [entry for entry in layout.drawn if entry not in ("row", ("", "BLANK1"))]
        self.assertEqual(
            told[told.index((result["label"], "ERROR")) :][:4],
            [(result["label"], "ERROR"), (result["detail"], "BLANK1"), "blearn.show_me", (result["hint"], "BLANK1")],
        )

    def test_the_panel_says_what_show_me_did_until_the_next_check(self):
        scenes.make_bench(legs=3)
        bpy.ops.blearn.check()

        def told():
            layout = LayoutRecorder()
            ui._draw_results(layout, ui.current_results(bpy.context), 9999)
            return [text for text, _icon in layout.labels if "selected in Edit Mode" in text]

        self.assertEqual(told(), [])
        bpy.ops.blearn.show_me(number=3)
        self.assertEqual(len(told()), 1)
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.blearn.check()
        self.assertEqual(told(), [])

    def test_in_edit_mode_the_panel_says_to_leave_out_the_tab_of_the_hint(self):
        bpy.context.window_manager.blearn_lesson = "3-02-material-slots"
        bpy.context.view_layer.objects.active = scenes.make_bench(name="Hammer")

        def told():
            layout = LayoutRecorder()
            ui._draw_results(layout, results, 9999)
            return sum(text == ui._IN_EDIT_MODE for text, _icon in layout.labels)

        bpy.ops.blearn.check()
        results = ui.current_results(bpy.context)
        self.assertEqual(told(), 0)
        bpy.ops.object.mode_set(mode="EDIT")
        hints = {result["hint"] for result in results if not result["ok"]}
        self.assertEqual(told(), sum("Tab for Edit Mode" in hint for hint in hints))
        self.assertGreater(told(), 0)
        bpy.ops.object.mode_set(mode="OBJECT")

    def test_no_text_is_cut_in_a_narrow_sidebar(self):
        scenes.make_bench(legs=3)
        bpy.ops.blearn.check()
        layout = LayoutRecorder()
        ui._draw_results(layout, ui.current_results(bpy.context), 130)
        for text, _icon in layout.labels:
            self.assertLessEqual(blf.dimensions(0, text)[0], 130, text)
        result = ui.current_results(bpy.context)[3]
        self.assertIn(" ".join((result["label"], result["detail"], result["hint"])), " ".join(" ".join(text for text, _icon in layout.labels).split()))

    def test_no_line_is_translated(self):
        # A line of a broken text can be a word of Blender, such as "Head", and a German Blender would then show "Kopf".
        scenes.make_bench(legs=3)
        bpy.ops.blearn.check()
        number = next(number for number, result in enumerate(ui.current_results(bpy.context)) if result["has_place"])
        bpy.context.view_layer.objects.active = bpy.data.objects["Bench"]
        bpy.ops.object.mode_set(mode="EDIT")
        with mock.patch.object(ui.show_me, "last_shown", (number, "1 face is selected in Edit Mode")):
            layout = LayoutRecorder()
            ui._draw_results(layout, ui.current_results(bpy.context), 130)
            self.assertIn("1 face is selected", " ".join(text for text, _icon in layout.labels))
            self.assertEqual(layout.translated, [])
        self.assertEqual(self.draw_panel().translated, [])
        bpy.ops.object.mode_set(mode="OBJECT")

    def test_the_same_problem_is_told_once(self):
        bpy.ops.blearn.check()
        results = ui.current_results(bpy.context)
        self.assertGreater(sum(result["detail"] == results[0]["detail"] for result in results), 1)
        layout = LayoutRecorder()
        ui._draw_results(layout, results, 9999)
        self.assertEqual(sum(text == results[0]["detail"] for text, _icon in layout.labels), 1)

    def test_the_buttons_stay_above_the_results(self):
        scenes.make_bench(legs=3)
        bpy.ops.blearn.check()
        self.assertEqual(self.draw_panel().operators[:3], ["blearn.load_starter", "blearn.check", "blearn.send_to_site"])

    def test_no_button_without_a_place(self):
        scenes.make_bench(name="Seat")
        bpy.ops.blearn.check()
        self.assertFalse(any(result["ok"] for result in ui.current_results(bpy.context)))
        self.assertNotIn("blearn.show_me", self.draw_panel().operators)

    def test_the_button_of_the_panel_shows_the_place(self):
        bench = scenes.make_bench(legs=3)
        bpy.ops.blearn.check()
        layout = self.draw_panel()
        self.assertEqual(bpy.ops.blearn.show_me(number=layout.buttons[0].number), {"FINISHED"})
        self.assertEqual((bpy.context.mode, bpy.context.object), ("EDIT_MESH", bench))
        # The results stay, so that the learner can press the next button.
        self.assertIsNotNone(ui.current_results(bpy.context))

    def test_load_starter_adds_slab(self):
        table = scenes.make_table(location=(5, 0, 0))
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
        text = self.report_of(load, expected="WARNING")
        self.assertTrue(
            text.startswith('Added "Slab.001" (the name "Slab" was already taken), but'),
            text,
        )
        self.assertIn('hidden inside "Slab".', text)
        self.assertEqual(
            {o.name for o in bpy.context.scene.objects}, {"Slab", "Slab.001"}
        )
        self.assertEqual(
            bpy.context.selected_objects, [bpy.data.objects["Slab.001"]]
        )

    def test_many_objects_are_only_counted(self):
        def added(*new):
            return ui._added_message(["House", "Box A", "Box B"], [SimpleNamespace(name=name) for name in new])

        self.assertEqual(added("House", "Box A", "Box B"), "Added 3 objects")
        self.assertEqual(added("House", "Box A.001", "Box B"), 'Added 3 objects (the name "Box A" was already taken)')
        self.assertEqual(added("House.001", "Box A.001", "Box B"), 'Added 3 objects (2 names were already taken, such as "House")')

    def test_load_starter_warns_about_the_default_cube(self):
        blearn.unregister()
        bpy.ops.wm.read_factory_settings(use_empty=False)  # Blender's own new file
        blearn.register()
        bpy.context.window_manager.blearn_lesson = LESSON_ID
        bpy.context.window_manager.blearn_lesson = LESSON_ID
        cube = bpy.data.objects["Cube"]

        text = self.report_of(ui.BLEARN_OT_load_starter, expected="WARNING")

        self.assertIn('hidden inside "Cube"', text)
        self.assertIn("press Delete", text)
        slab = bpy.data.objects["Slab"]
        self.assertEqual(bpy.context.selected_objects, [slab])
        self.assertEqual(bpy.context.view_layer.objects.active, slab)
        self.assertIn(cube, list(bpy.context.scene.objects))
        self.assertTrue(cube.visible_get())

    def test_load_starter_ignores_hidden_and_distant_meshes(self):
        scenes.make_table(name="Hidden").hide_set(True)
        scenes.make_table(name="Far", location=(5, 0, 0))
        scenes.make_table(name="Below", location=(0, 0, -0.1))  # its top touches the slab
        text = self.report_of(ui.BLEARN_OT_load_starter)
        self.assertEqual(text, 'Added "Slab"')

    def test_load_starter_from_edit_mode(self):
        table = scenes.make_table(location=(5, 0, 0))
        bpy.context.view_layer.objects.active = table
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.blearn.load_starter()
        self.assertEqual(bpy.context.mode, "OBJECT")
        self.assertEqual(bpy.context.selected_objects, [bpy.data.objects["Slab"]])

    def test_load_starter_while_a_linked_collection_is_active(self):
        # Nothing can be put into a collection of another file, so the starter goes into the scene.
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "library.blend"
            bpy.data.libraries.write(str(path), {bpy.data.collections.new("Linked")})
            bpy.data.collections.remove(bpy.data.collections["Linked"])
            with bpy.data.libraries.load(str(path), link=True) as (_source, target):
                target.collections = ["Linked"]
            bpy.context.scene.collection.children.link(target.collections[0])
            layer = bpy.context.view_layer
            layer.active_layer_collection = layer.layer_collection.children["Linked"]
            self.assertIsNotNone(bpy.context.collection.library)
            self.assertEqual(bpy.ops.blearn.load_starter(), {"FINISHED"})
        self.assertEqual(bpy.context.selected_objects, [bpy.data.objects["Slab"]])
        self.assertIn("Slab", bpy.context.scene.collection.objects)

    def test_a_starter_that_cannot_be_read_is_told_and_leaves_the_scene(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "starter.blend"
            path.write_bytes(b"half a download")
            fake = mock.Mock()
            with mock.patch.object(ui.lessons, "starter_path", return_value=path):
                self.assertEqual(ui.BLEARN_OT_load_starter.execute(fake, bpy.context), {"CANCELLED"})
        self.assertEqual(fake.report.call_args.args, ({"ERROR"}, "The starter file can't be read. Install the Blearn extension again"))
        self.assertEqual(len(bpy.context.scene.objects), 0)

    def test_the_lesson_is_kept_for_the_next_start_of_blender(self):
        kept = types.SimpleNamespace(lesson="", site_url="")
        with mock.patch.object(ui, "_preferences", return_value=kept):
            bpy.context.window_manager.blearn_lesson = "2-03-extrude"
            self.assertEqual(kept.lesson, "2-03-extrude")
            for saved, expected in (("2-03-extrude", "2-03-extrude"), ("a lesson that is gone", "1-01-look-around"), ("", "1-01-look-around")):
                bpy.context.window_manager.property_unset("blearn_lesson")  # as in a Blender that just started
                blearn.unregister()
                kept.lesson = saved
                blearn.register()
                self.assertEqual(bpy.context.window_manager.blearn_lesson, expected)

    def test_a_lesson_without_a_starter_says_so(self):
        for lesson, message in (("1-03-add-objects", "This lesson has no starter file"), (LESSON_ID, "The starter file is missing. Install the Blearn extension again")):
            bpy.context.window_manager.blearn_lesson = lesson
            said = mock.Mock()
            with mock.patch.object(lessons, "LESSONS", ROOT / "nowhere"):
                self.assertFalse(ui.BLEARN_OT_load_starter.poll.__func__(said, bpy.context))
            said.poll_message_set.assert_called_once_with(message)

    def test_a_starter_brings_all_its_clips_and_they_stay_in_the_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "starter.blend"
            fighter = bpy.data.objects.new("Rig", None)
            for name in ("Idle", "Walk"):
                fighter.animation_data_create().action = None
                fighter.keyframe_insert("location", frame=1)
                fighter.animation_data.action.name = name
                fighter.animation_data.action.use_fake_user = True
            bpy.data.libraries.write(str(path), {fighter, *bpy.data.actions})
            bpy.data.objects.remove(fighter)
            for action in list(bpy.data.actions):
                bpy.data.actions.remove(action)
            with mock.patch.object(ui.lessons, "starter_path", return_value=path):
                self.assertEqual(bpy.ops.blearn.load_starter(), {"FINISHED"})
        self.assertEqual({action.name: action.use_fake_user for action in bpy.data.actions}, {"Idle": True, "Walk": True})
        self.assertEqual(bpy.data.objects["Rig"].animation_data.action.name, "Walk")

    def test_the_camera_of_a_starter_is_the_one_that_renders(self):
        own = bpy.data.objects.new("Own", bpy.data.cameras.new("Own"))
        bpy.context.scene.collection.objects.link(own)
        bpy.context.scene.camera = own
        bpy.ops.blearn.load_starter()  # this one has no camera
        self.assertEqual(bpy.context.scene.camera, own)
        bpy.context.window_manager.blearn_lesson = "4-01-three-point-light"
        bpy.ops.blearn.load_starter()
        self.assertEqual(bpy.context.scene.camera, bpy.data.objects["Camera"])

    def test_send_url_for_last_results(self):
        scenes.make_bench(legs=3)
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
            "passed": 5,
            "total": 6,
            "checks": [1, 1, 1, 0, 1, 1],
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
            self.assertIsNotNone(ui.current_results(bpy.context))
            wm.blearn_lesson = "2-04-other"
            self.assertIsNone(ui.current_results(bpy.context))
            self.assertFalse(bpy.ops.blearn.send_to_site.poll())
            wm.blearn_lesson = LESSON_ID
            self.assertIsNone(ui.current_results(bpy.context))

    def test_results_of_another_lesson_are_not_shown_or_sent(self):
        # Blender can change the lesson without calling the update function.
        results = [{"ok": True, "label": "Old check", "detail": "", "hint": ""}]
        ui._set_last_results({"lesson_id": "2-04-other", "results": results})
        self.assertFalse(bpy.ops.blearn.send_to_site.poll())
        texts = [text for text, _icon in self.draw_panel().labels]
        self.assertNotIn("Old check", texts)
        self.assertNotIn("1 of 1 checks pass", texts)

    def test_opening_a_file_clears_results(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "other.blend")
            bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
            # Twice: the handler must still be there after the first load.
            for _ in range(2):
                scenes.make_table()
                bpy.ops.blearn.check()
                self.assertTrue(bpy.ops.blearn.send_to_site.poll())
                bpy.ops.wm.open_mainfile(filepath=path)
                self.assertIsNone(ui.current_results(bpy.context))
                self.assertFalse(bpy.ops.blearn.send_to_site.poll())

    def test_a_new_file_keeps_the_lesson(self):
        # An exercise says "start a new Blender file, load a fresh starter": it must be the same lesson.
        bpy.ops.wm.read_homefile()
        self.assertEqual(bpy.context.window_manager.blearn_lesson, LESSON_ID)

    def test_unregister_removes_the_file_load_handler(self):
        handlers = bpy.app.handlers.load_post
        self.assertEqual(handlers[:].count(ui._on_file_load), 1)
        blearn.unregister()
        self.assertNotIn(ui._on_file_load, handlers[:])
        blearn.register()

    def test_unreadable_lesson_leaves_nothing_registered(self):
        blearn.unregister()
        broken = mock.patch.object(lessons, "all_lessons", side_effect=ValueError)
        with broken, self.assertRaises(ValueError):
            blearn.register()
        self.assertFalse(hasattr(bpy.types, "BLEARN_OT_check"))
        blearn.register()

    def test_site_url_preference_wins_over_config(self):
        config = ROOT / "extension" / "blearn" / "config.json"
        built_in = json.loads(config.read_text(encoding="utf-8"))["siteUrl"].rstrip("/")
        self.assertEqual(lessons.site_url(), built_in)
        addon = bpy.context.preferences.addons.new()
        self.addCleanup(bpy.context.preferences.addons.remove, addon)
        addon.module = "blearn"
        self.assertEqual(lessons.site_url(), built_in)
        for typed, used in (
            (" https://example.com/ ", "https://example.com"),
            ("example.com", "https://example.com"),
            ("localhost:3100", "http://localhost:3100"),
        ):
            with self.subTest(typed):
                addon.preferences.site_url = typed
                self.assertEqual(lessons.site_url(), used)

    def test_panel_before_check(self):
        layout = self.draw_panel()
        self.assertEqual(layout.labels, [])
        self.assertEqual(
            layout.operators,
            ["blearn.load_starter", "blearn.check", "blearn.send_to_site"],
        )

    def test_panel_shows_detail_then_hint_under_failed_check(self):
        scenes.make_bench(legs=3)
        bpy.ops.blearn.check()
        labels = self.draw_panel().labels
        texts = [text for text, _icon in labels]
        self.assertIn("5 of 6 checks pass", texts)
        checks = lessons.get_lesson(LESSON_ID)["checks"]
        self.assertEqual(
            [icon for text, icon in labels if text in {c["label"] for c in checks}],
            ["ERROR"] + ["CHECKMARK"] * 5,  # a failed check never hides under the edge of the window
        )
        failed = texts.index("Rests on 4 feet of equal length")
        self.assertEqual(
            " ".join(text for text in texts[failed + 1 : texts.index(checks[0]["label"])] if text),
            f"Rests on 3 places, needs 4 {checks[3]['hint']}",
        )

    def test_a_key_combination_stays_on_one_line(self):
        text = "Press Ctrl + Z until the legs are gone, or Ctrl + Shift + Z to get them back."
        for room in range(60, 400, 7):
            lines = ui._wrap(text, room)
            self.assertEqual(" ".join(lines), text)
            for line in lines:
                self.assertFalse(line.startswith("+") or line.endswith("+"), lines)

    def test_a_size_stays_on_one_line(self):
        text = "The gap is too wide (0.05 m), it needs 0.01 m or less. The lamp has 160 W."
        for room in range(60, 400, 7):
            lines = ui._wrap(text, room)
            self.assertEqual(" ".join(lines), text)
            for line in lines:
                self.assertFalse(line.split()[0].rstrip("),.") in ("m", "W"), lines)

    def test_an_empty_text_takes_no_line(self):
        self.assertEqual(ui._wrap("", 200), [])
        self.assertEqual(ui._wrap("  ", 200), [])

    def test_bundled_lessons_match_source(self):
        name = f"{LESSON_ID}.json"
        source = json.loads((ROOT / "lessons" / name).read_text(encoding="utf-8"))
        bundled = ROOT / "extension" / "blearn" / "lessons" / name
        self.assertEqual(json.loads(bundled.read_text(encoding="utf-8")), source)
        self.assertEqual(lessons.get_lesson(LESSON_ID), source)
        self.assertIsNone(lessons.get_lesson("nope"))
