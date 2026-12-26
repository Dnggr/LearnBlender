"""Tests of the rules about the saved file: file_saved, file_later_version, file_beside, file_objects and file_unchanged.

Every file is saved into a new folder that the test makes in the temporary folder and removes again.

Blender clears "has unsaved changes" when its window handles the news of a save or of an opened
file. Without a window that never happens: here every file with a name says it has unsaved
changes. So the tests hand the rules a context whose file says what a window would say. What
Blender itself reports without a window is tested in `test_what_blender_reports_without_a_window`.
"""

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import bpy

import scenes
from blearn import checker, rules

OK = (True, "")
NEVER = "This file was never saved, so it has no name yet"
LESSON_FILE = Path(__file__).resolve().parents[2] / "lessons" / "1-05-saving.json"


class Context:
    """`bpy.context`, with a file that has unsaved changes or not, as a window would know."""

    class Data:
        def __init__(self, dirty):
            self.is_dirty = dirty

        def __getattr__(self, name):
            return getattr(bpy.data, name)

    def __init__(self, dirty=False):
        self.blend_data = self.Data(dirty)

    def __getattr__(self, name):
        return getattr(bpy.context, name)


def crate(name="Crate"):
    return scenes.make_box(size=(2, 2, 2), name=name)


def barrel(name="Barrel", location=(0, 0, 2)):
    return scenes.make_cylinder(sides=32, radius=1, depth=2, name=name, location=location)


def save_as(path):
    """Shift + Ctrl + S, a name and Save As."""
    bpy.ops.wm.save_as_mainfile(filepath=str(path))


def save():
    """Ctrl + S in a file that has a name."""
    bpy.ops.wm.save_mainfile()


def save_incremental():
    """File > Save Incremental."""
    bpy.ops.wm.save_mainfile(incremental=True)


def open_file(path):
    """File > Open, or File > Open Recent."""
    bpy.ops.wm.open_mainfile(filepath=str(path))


def snapshot(folder):
    """Every file of the folder with its size and the time it was written."""
    return {
        entry.name: (entry.stat().st_size, entry.stat().st_mtime_ns, entry.is_dir())
        for entry in os.scandir(folder)
    }


class FileRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.folder = Path(tempfile.mkdtemp(prefix="blearn-files-"))

    def tearDown(self):
        # Leave the saved file before its folder goes.
        scenes.reset()
        shutil.rmtree(self.folder, ignore_errors=True)

    def two_versions(self, folder=None, first="stack.blend", second=None):
        """The exercise as asked: the crate alone in the first file, crate and barrel in the open second one."""
        folder = folder or self.folder
        folder.mkdir(parents=True, exist_ok=True)
        scenes.reset()
        crate()
        save_as(folder / first)
        barrel()
        if second:
            save_as(folder / second)
        else:
            save_incremental()
        return folder

    def judge(self, dirty=False, first="stack.blend"):
        """What each file rule says, for a file that a window would call saved or changed."""
        context = Context(dirty)
        return {
            "saved": rules.file_saved(context),
            "later": rules.file_later_version(context, first=first),
            "beside": rules.file_beside(context, file=first),
            "objects": rules.file_objects(context, file=first, has=["Crate"], lacks=["Barrel"]),
            "unchanged": rules.file_unchanged(context),
        }

    def assert_all_pass(self, **options):
        self.assertEqual(self.judge(**options), dict.fromkeys(("saved", "later", "beside", "objects", "unchanged"), OK))

    def assert_fails(self, wanted, **options):
        """Exactly the rules in `wanted` fail, each with its message."""
        found = {name: result[1] for name, result in self.judge(**options).items() if not result[0]}
        self.assertEqual(found, wanted)

    # What Blender does, which the rules rely on.

    def test_what_blender_reports_without_a_window(self):
        scenes.reset()
        self.assertEqual((bpy.data.filepath, bpy.data.is_saved, bpy.data.is_dirty), ("", False, False))
        bpy.ops.ed.undo_push(message="A change")
        self.assertTrue(bpy.data.is_dirty)
        save_as(self.folder / "stack.blend")
        self.assertEqual(Path(bpy.data.filepath), self.folder / "stack.blend")
        self.assertTrue(bpy.data.is_saved)
        # Only a window clears this, so nothing here can show a saved file as unchanged.
        self.assertTrue(bpy.data.is_dirty)

    def test_save_incremental_names_the_next_free_number(self):
        crate()
        save_as(self.folder / "stack.blend")
        save_incremental()
        self.assertEqual(Path(bpy.data.filepath).name, "stack1.blend")
        open_file(self.folder / "stack.blend")
        save_incremental()
        self.assertEqual(Path(bpy.data.filepath).name, "stack2.blend")
        self.assertEqual(sorted(snapshot(self.folder)), ["stack.blend", "stack1.blend", "stack2.blend"])

    def test_the_second_save_leaves_a_backup_beside_the_file(self):
        crate()
        save_as(self.folder / "stack.blend")
        self.assertEqual(sorted(snapshot(self.folder)), ["stack.blend"])
        barrel()
        save()
        self.assertEqual(sorted(snapshot(self.folder)), ["stack.blend", "stack.blend1"])
        with bpy.data.libraries.load(str(self.folder / "stack.blend1")) as (source, _target):
            self.assertEqual(sorted(source.objects), ["Crate"])

    # The right result, and other right ways to it.

    def test_two_versions_made_with_save_incremental_pass(self):
        self.two_versions()
        self.assertEqual(Path(bpy.data.filepath).name, "stack1.blend")
        self.assert_all_pass()

    def test_other_names_for_the_second_version_pass(self):
        for second in ("stack2.blend", "stack 2.blend", "stack_final.blend", "Stack-new.blend", "STACK1.BLEND"):
            with self.subTest(second):
                self.two_versions(self.folder / second.replace(".", "_"), second=second)
                self.assert_all_pass()

    def test_other_capitals_in_the_first_name_pass(self):
        for first in ("Stack.blend", "STACK.BLEND"):
            with self.subTest(first):
                self.two_versions(self.folder / first.replace(".", "_"), first=first)
                self.assert_all_pass()

    def test_a_folder_with_spaces_and_other_letters_passes(self):
        self.two_versions(self.folder / "My Blender files" / "Übung 1")
        self.assert_all_pass()

    def test_a_second_version_saved_many_times_passes(self):
        self.two_versions()
        for _ in range(3):
            save()
        self.assertIn("stack1.blend1", snapshot(self.folder))
        self.assert_all_pass()

    def test_more_objects_in_either_file_pass(self):
        scenes.reset()
        crate()
        scenes.make_box(name="Lid", location=(5, 0, 0))
        save_as(self.folder / "stack.blend")
        barrel()
        scenes.add_object("Empty")
        save_incremental()
        self.assert_all_pass()

    def test_a_third_version_passes(self):
        self.two_versions()
        scenes.make_box(name="Lid", location=(5, 0, 0))
        save_incremental()
        self.assertEqual(Path(bpy.data.filepath).name, "stack2.blend")
        self.assert_all_pass()

    # Wrong results.

    def test_never_saved(self):
        crate()
        barrel()
        self.assert_fails(dict.fromkeys(("saved", "later", "beside", "objects", "unchanged"), NEVER), dirty=True)

    def test_saved_and_changed_since(self):
        self.two_versions()
        self.assert_fails({"unchanged": '"stack1.blend" has changes that are not saved yet'}, dirty=True)

    def test_only_one_version_and_it_is_the_first(self):
        crate()
        barrel()
        save_as(self.folder / "stack.blend")
        self.assert_fails(
            {
                "later": 'The open file is "stack.blend". That is the first version, not the second',
                "objects": '"stack.blend" is the open file. Open your second version to have this checked',
            }
        )

    def test_only_one_version_and_it_is_the_second(self):
        crate()
        barrel()
        save_as(self.folder / "stack1.blend")
        missing = f'No file named "stack.blend" in the folder "{self.folder.name}", where the open file is'
        self.assert_fails({"beside": missing, "objects": missing})

    def test_the_right_files_with_the_first_one_open(self):
        self.two_versions()
        open_file(self.folder / "stack.blend")
        self.assert_fails(
            {
                "later": 'The open file is "stack.blend". That is the first version, not the second',
                "objects": '"stack.blend" is the open file. Open your second version to have this checked',
            }
        )

    def test_the_versions_swapped(self):
        crate()
        barrel()
        save_as(self.folder / "stack.blend")
        bpy.data.objects.remove(bpy.data.objects["Barrel"])
        save_incremental()
        self.assert_fails({"objects": '"stack.blend" already has an object named "Barrel"'})

    def test_a_barrel_with_almost_that_name_is_a_barrel_too(self):
        crate()
        other = barrel()
        for number, name in enumerate(("barrel", "Barrel ", "Barrel.001", "Barrels")):
            other.name = name
            save_as(self.folder / f"{number}.blend")
            save_as(self.folder / "open.blend")
            result = rules.file_objects(Context(), file=f"{number}.blend", has=["Crate"], lacks=["Barrel", "Cylinder"])
            told = f'"{number}.blend" already has an object named "{name}"'
            self.assertEqual(result, OK if name == "Barrels" else (False, told), name)

    def test_the_first_version_overwritten_by_the_second(self):
        crate()
        save_as(self.folder / "stack.blend")
        barrel()
        save()  # Ctrl + S, where Save Incremental was meant
        save_incremental()
        self.assert_fails({"objects": '"stack.blend" already has an object named "Barrel"'})

    def test_the_first_version_saved_before_the_cube_was_named(self):
        crate("Cube")
        save_as(self.folder / "stack.blend")
        bpy.data.objects["Cube"].name = "Crate"
        barrel()
        save_incremental()
        self.assert_fails({"objects": '"stack.blend" has no object named "Crate"'})

    def test_saved_with_the_name_blender_offers(self):
        crate()
        barrel()
        save_as(self.folder / "untitled.blend")
        missing = f'No file named "stack.blend" in the folder "{self.folder.name}", where the open file is'
        self.assert_fails(
            {
                "later": 'The open file is "untitled.blend". The name of the second version must start with '
                '"stack" and end in .blend, like "stack1.blend"',
                "beside": missing,
                "objects": missing,
            }
        )

    def test_the_names_of_the_follow_along_files(self):
        self.two_versions(first="crates.blend")
        self.assertEqual(Path(bpy.data.filepath).name, "crates1.blend")
        missing = f'No file named "stack.blend" in the folder "{self.folder.name}", where the open file is'
        self.assert_fails(
            {
                "later": 'The open file is "crates1.blend". The name of the second version must start with '
                '"stack" and end in .blend, like "stack1.blend"',
                "beside": missing,
                "objects": missing,
            }
        )

    def test_the_two_versions_in_different_folders(self):
        crate()
        save_as(self.folder / "stack.blend")
        barrel()
        (self.folder / "Later").mkdir()
        save_as(self.folder / "Later" / "stack1.blend")
        missing = 'No file named "stack.blend" in the folder "Later", where the open file is'
        self.assert_fails({"beside": missing, "objects": missing})

    def test_the_backup_file_open(self):
        self.two_versions()
        save()
        open_file(self.folder / "stack1.blend1")
        self.assert_fails(
            {"later": 'The open file is "stack1.blend1". That is a backup file of Blender, not a version you saved yourself'}
        )

    def test_a_second_version_made_with_save_copy(self):
        crate()
        save_as(self.folder / "stack.blend")
        barrel()
        bpy.ops.wm.save_as_mainfile(filepath=str(self.folder / "stack1.blend"), copy=True)
        self.assertEqual(Path(bpy.data.filepath).name, "stack.blend")
        self.assert_fails(
            {
                "later": 'The open file is "stack.blend". That is the first version, not the second',
                "objects": '"stack.blend" is the open file. Open your second version to have this checked',
            },
            dirty=False,
        )

    def test_a_name_without_the_ending(self):
        crate()
        save_as(self.folder / "stack.blend")
        barrel()
        save_as(self.folder / "stack1")
        self.assert_fails(
            {
                "later": 'The open file is "stack1". The name of the second version must start with '
                '"stack" and end in .blend, like "stack1.blend"'
            }
        )

    def test_a_first_version_that_is_not_a_blender_file(self):
        (self.folder / "stack.blend").write_text("Not a model", encoding="utf-8")
        crate()
        barrel()
        save_as(self.folder / "stack1.blend")
        self.assert_fails({"objects": '"stack.blend" could not be read as a Blender file'})

    def test_a_folder_with_the_name_of_the_first_version(self):
        (self.folder / "stack.blend").mkdir()
        crate()
        barrel()
        save_as(self.folder / "stack1.blend")
        missing = f'No file named "stack.blend" in the folder "{self.folder.name}", where the open file is'
        self.assert_fails({"beside": missing, "objects": missing})

    def test_the_folder_of_the_open_file_is_gone(self):
        self.two_versions(self.folder / "Gone")
        scenes_folder = self.folder / "Gone"
        for path in scenes_folder.iterdir():
            path.unlink()
        scenes_folder.rmdir()
        missing = 'No file named "stack.blend" in the folder "Gone", where the open file is'
        self.assert_fails({"beside": missing, "objects": missing})

    # The rules only read.

    def test_the_rules_leave_every_file_and_the_scene_as_they_are(self):
        self.two_versions()
        save()  # so there is a backup too
        (self.folder / "notes.txt").write_text("Mine", encoding="utf-8")
        files = snapshot(self.folder)
        objects = sorted(obj.name for obj in bpy.data.objects)
        path = bpy.data.filepath
        self.assert_all_pass()
        self.assert_fails({"unchanged": '"stack1.blend" has changes that are not saved yet'}, dirty=True)
        self.assertEqual(snapshot(self.folder), files)
        self.assertEqual(sorted(obj.name for obj in bpy.data.objects), objects)
        self.assertEqual(len(bpy.data.libraries), 0)
        self.assertEqual(bpy.data.filepath, path)

    def test_looking_into_a_file_does_not_count_as_a_change(self):
        self.two_versions()
        first = self.folder / "stack.blend"
        # A new file is the only one that Blender calls unchanged without a window.
        scenes.reset()
        self.assertFalse(bpy.data.is_dirty)
        self.assertEqual(rules._objects_in(bpy.context, str(first)), {"Crate"})
        self.assertFalse(bpy.data.is_dirty)
        self.assertEqual((len(bpy.data.objects), len(bpy.data.libraries)), (0, 0))

    # The hints of the lesson.

    def test_no_hint_for_a_rule_that_has_no_file_to_look_at(self):
        checks = [
            {"rule": "file_saved", "label": "Saved", "hint": "Save it."},
            {"rule": "file_later_version", "label": "Second", "first": "stack.blend", "hint": "Save As."},
            {"rule": "file_beside", "label": "Beside", "file": "stack.blend", "hint": "Make it."},
            {"rule": "file_objects", "label": "Inside", "file": "stack.blend", "has": ["Crate"], "hint": "Open it."},
            {"rule": "file_unchanged", "label": "Unchanged", "hint": "Ctrl + S."},
        ]

        def hints(dirty=False):
            results = checker.run_checks(Context(dirty), {"checks": checks})
            return {result["label"]: result["hint"] for result in results if not result["ok"]}

        crate()
        self.assertEqual(hints(), {"Saved": "Save it.", "Second": "", "Beside": "", "Inside": "", "Unchanged": ""})
        save_as(self.folder / "stack1.blend")
        self.assertEqual(hints(dirty=True), {"Beside": "Make it.", "Inside": "", "Unchanged": "Ctrl + S."})
        save_as(self.folder / "stack.blend")
        self.assertEqual(hints(), {"Second": "Save As.", "Inside": ""})
        barrel()
        save_incremental()
        # stack1.blend is there already, so this is the next free number.
        self.assertEqual(Path(bpy.data.filepath).name, "stack2.blend")
        self.assertEqual(hints(), {})


class FileLessonTests(unittest.TestCase):
    """The exercise of lesson 1-05, with its own checks and hints."""

    def setUp(self):
        scenes.reset()
        self.lesson = json.loads(LESSON_FILE.read_text(encoding="utf-8"))
        self.folder = Path(tempfile.mkdtemp(prefix="blearn-files-"))

    def tearDown(self):
        scenes.reset()
        shutil.rmtree(self.folder, ignore_errors=True)

    def failed(self, dirty=False):
        results = checker.run_checks(Context(dirty), self.lesson)
        return [result["label"] for result in results if not result["ok"]]

    def test_the_exercise_passes(self):
        crate()
        save_as(self.folder / "stack.blend")
        barrel()
        save_incremental()
        self.assertEqual(self.failed(), [])

    def test_checking_is_not_a_change_itself(self):
        """Blender marks a file as changed when an action goes into the steps for Ctrl + Z.

        Check my work must stay out of them, and the chosen lesson must not be kept in the
        file, or the check "Every change is saved" could never pass.
        """
        from blearn import ui

        self.assertNotIn("UNDO", getattr(ui.BLEARN_OT_check, "bl_options", {"REGISTER"}))
        self.assertNotIn("UNDO", getattr(ui.BLEARN_OT_send_to_site, "bl_options", {"REGISTER"}))
        source = Path(ui.__file__).read_text(encoding="utf-8")
        self.assertIn("bpy.types.WindowManager.blearn_lesson", source)

    def test_every_check_has_a_hint(self):
        for check in self.lesson["checks"]:
            self.assertTrue(check.get("hint"), check["label"])

    def test_a_new_file_gets_one_hint(self):
        bpy.ops.wm.read_factory_settings()
        results = checker.run_checks(Context(), self.lesson)
        self.assertEqual(checker.summarize(results)[0], 0)
        self.assertEqual([result["rule"] for result in results if result["hint"]], ["file_saved", "object_exists", "object_exists"])


if __name__ == "__main__":
    unittest.main()
