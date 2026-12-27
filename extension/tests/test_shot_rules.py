"""Tests of the rules about one shot with three simulations. The wall falls by keyframes, and the flag is moved by Blender's own cloth."""

import math
import sys
import time
import unittest
from pathlib import Path

import bpy
from mathutils import Vector

import scenes
from blearn import fluid_rules, shot_rules
from test_fluid_rules import Asking

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "solutions"))

import facts  # noqa: E402
import fluids  # noqa: E402
import studio  # noqa: E402
import weaving  # noqa: E402

WALL = {"pieces": "Stone", "name": "Ball", "least": 6}
FLAG = {"name": "Flag", "to": "Pole"}


def flag_end(flag, end=40, baked=True):
    cache = next(modifier for modifier in flag.modifiers if modifier.type == "CLOTH").point_cache
    cache.frame_end = end
    facts.click(flag)
    if baked:
        with facts.in_viewport(), bpy.context.temp_override(point_cache=cache):
            bpy.ops.ptcache.bake(bake=True)
    return cache


class ShotRuleTests(Asking, unittest.TestCase):
    def setUp(self):
        scenes.reset()
        rules = fluids.by_hand(fluid_rules)  # a domain that the bpy module can't work out counts
        rules.__enter__()
        self.addCleanup(rules.__exit__, None, None, None)
        self.stones = [scenes.make_box((0.5, 0.3, 0.3), name="Stone" + (f".{number:03}" if number else "")) for number in range(6)]
        for number, stone in enumerate(self.stones):
            home = Vector((0.5 * (number % 3) - 0.5, 0, 0.3 * (number // 3)))
            for frame in range(1, 41):
                # The three stones above slide off from frame 20 on.
                stone.location = home + Vector((0, 0.05 * max(0, frame - 20) if number > 2 else 0, 0))
                stone.keyframe_insert("location", frame=frame)
        ball = scenes.make_box((0.3, 0.3, 0.3), name="Ball")
        for frame in range(1, 41):
            ball.location = (0, 0.05 * frame - 1.5, 0.3)
            ball.keyframe_insert("location", frame=frame)
        bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 40
        self.camera = studio.add_camera((1, 7, 1.5), studio.aim((1, 7, 1.5), (-0.5, 0, 1)), 35)
        bpy.context.scene.frame_set(35)

    def fly(self, frame=35, **more):
        _pole, flag, _kept = weaving.flag(way=180, blow=20, frame=1, make_still=False, **more)
        bpy.context.scene.frame_end = 40
        flag_end(flag)
        bpy.context.scene.frame_set(frame)
        return flag

    def test_breaks_now(self):
        self.good("breaks_now", **WALL)
        self.bad(shot_rules.NOT_YET, "breaks_now", place=False, **{**WALL, "least": 10})
        bpy.context.scene.frame_set(10)
        self.bad("You are at frame 10, and there the wall still stands", "breaks_now", **WALL)
        self.assertEqual(bpy.context.scene.frame_current, 10)
        self.stones[0].animation_data_clear()
        self.bad(shot_rules.NOT_YET, "breaks_now", place=False, **WALL)

    def test_breaks_now_counts_the_pieces(self):
        for stone in self.stones[4:]:
            stone.animation_data_clear()
            stone.keyframe_insert("location", frame=1)
        self.bad("only 1 of 6 pieces have left their place", "breaks_now", **WALL)
        self.good("breaks_now", part=0.1, **WALL)

    def test_flies_now(self):
        self.bad('No object named "Flag"', "flies_now", place=False, **FLAG)
        self.fly()
        self.good("flies_now", **FLAG)
        bpy.context.scene.frame_set(1)
        self.bad("flat as a board", "flies_now", **FLAG)

    def test_flies_now_without_wind(self):
        self.fly(pinned="corner", strength=0)
        self.bad("hangs down", "flies_now", **FLAG)

    def test_flies_now_without_a_pin(self):
        self.fly(pinned=None)
        self.bad('"Flag" has left "Pole"', "flies_now", **FLAG)

    def test_sims_fit(self):
        self.bad('No object named "Flag"', "sims_fit", place=False, name="Flag")
        flag = self.fly()
        self.bad("There is no fluid domain", "sims_fit", place=False, name="Flag")
        box = fluids.cube(size=(1.6, 1.6, 3), at=(3, 0, 1.5))
        settings = fluids.gas_domain(box, 48, 40)
        self.good("sims_fit", name="Flag")
        settings.cache_frame_end = 39
        self.bad("The fire burns from frame 1 to 39, and the shot goes from 1 to 40", "sims_fit", name="Flag")
        settings.cache_frame_end = 60
        self.good("sims_fit", name="Flag")
        bpy.context.scene.frame_end = 60
        self.bad('"Flag" moves from frame 1 to 40, and the shot goes from 1 to 60', "sims_fit", name="Flag")
        facts.click(flag)
        with facts.in_viewport(), bpy.context.temp_override(point_cache=flag.modifiers["Cloth"].point_cache):
            bpy.ops.ptcache.free_bake()
        self.bad("is not baked yet", "sims_fit", name="Flag")
        flag.modifiers.clear()
        self.bad("is no cloth yet", "sims_fit", name="Flag")

    def sees(self, words=None, place=True, names=("Flag",), **more):
        if words is None:
            self.good("shot_sees", pieces="Stone", names=list(names), **more)
        else:
            self.bad(words, "shot_sees", place=place, pieces="Stone", names=list(names), **more)

    def test_shot_sees(self):
        self.sees('No object named "Flag"', place=False)
        self.fly()
        self.sees()
        self.sees("The wall is only", wide=0.9)
        self.camera.rotation_euler.z += math.radians(180)
        self.sees("looks away from the wall")
        self.camera.rotation_euler.z += math.radians(180 - 25)
        self.sees("In this frame")
        bpy.context.scene.camera = None
        self.sees("The scene has no active camera", place=False)

    def test_shot_sees_what_is_hidden(self):
        flag = self.fly()
        screen = scenes.make_box((9, 0.1, 9), name="Screen", location=(0, 5, 0))
        self.sees("Something stands between the camera and the wall")
        screen.hide_render = True
        self.sees()
        screen.hide_render = False
        fluids.gas_domain(screen, 48, 40)
        self.sees()
        flag.hide_render = True
        self.sees('"Flag" is off in the render')

    def test_shot_sees_through_a_flat_lens(self):
        self.fly()
        self.camera.data.type, self.camera.data.ortho_scale = "ORTHO", 7
        self.sees()
        self.camera.data.ortho_scale = 1
        self.sees("In this frame")

    def test_fast_and_nothing_moves(self):
        self.fly()
        before = bpy.context.scene.frame_current
        start = time.perf_counter()
        self.good("breaks_now", **WALL)
        self.good("flies_now", **FLAG)
        self.sees()
        self.assertLess(time.perf_counter() - start, 1)
        self.assertEqual(bpy.context.scene.frame_current, before)


if __name__ == "__main__":
    unittest.main()
