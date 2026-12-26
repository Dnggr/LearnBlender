"""Tests for solutions/replay.py: it must find a text that does not give the picture of its step."""

import contextlib
import io
import sys
import unittest
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "solutions"))

import common  # noqa: E402
from replay import Replay, choose  # noqa: E402


def step(text="Press E, then Z, type 0.5.", **other):
    return {"id": "s1", "text": text, "model": "tall", "mode": "edit", "selectMode": "face", "select": ["top"], **other}


class ReplayTest(unittest.TestCase):
    def setUp(self):
        """A cube of 2 m, and a build of it after its upper face went up by 0.5 m with E."""
        common.reset_scene()
        self.cube()
        self.click_top()
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 0, 0.5)})
        bpy.ops.object.mode_set(mode="OBJECT")
        mesh = bpy.context.object.data
        faces = [list(face.vertices) for face in mesh.polygons]
        top = [face.index for face in mesh.polygons if face.center.z > 1.49]
        self.build = {
            "faces": faces,
            "groups": {"top": top, "rest": [number for number in range(len(faces)) if number not in top]},
            "shapes": {"tall": [value for vert in mesh.vertices for value in vert.co]},
        }
        self.cube()

    def cube(self):
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj)
        bpy.ops.mesh.primitive_cube_add()
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")

    def click_top(self):
        choose(lambda face: face.normal.z > 0.9)

    def run_step(self, shown):
        return Replay({"steps": [shown]}, self.build).step(1, self.click_top)

    def refuses(self, shown, words):
        told = io.StringIO()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(told):
            self.run_step(shown)
        self.assertIn(words, told.getvalue())

    def test_a_true_text_passes(self):
        self.assertIn("steps [1]", self.run_step(step()).line())

    def test_a_wrong_number(self):
        self.refuses(step("Press E, then Z, type 0.4."), "the shape tall")

    def test_a_missing_key(self):
        self.refuses(step("Pull the upper face up."), "the shape tall")

    def test_a_wrong_selection(self):
        self.refuses(step(select=["rest"]), "selected face parts")

    def test_a_wrong_select_mode(self):
        self.refuses(step(selectMode="edge"), "edge select")

    def test_a_wrong_mode(self):
        self.refuses(step(mode="object"), "object mode")


if __name__ == "__main__":
    unittest.main()
