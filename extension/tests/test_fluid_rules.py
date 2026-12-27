"""Tests of the rules about water. The files of the cache are written by hand, because the bpy module can't bake water."""

import importlib.util
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

import bpy
import numpy as np

import scenes
from blearn import checker, fluid_rules

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "solutions"))

import fluids  # noqa: E402


def pool(level=0.65, wide=1.0, deep=0.25):
    x, y = np.meshgrid(np.linspace(-wide, wide, 60), np.linspace(-deep, deep, 20))
    return np.stack([x.ravel(), y.ravel(), np.full(x.size, level)], 1)


class FluidRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        bpy.ops.wm.save_as_mainfile(filepath=str(self.folder / "work.blend"))
        rules = fluids.by_hand(fluid_rules)
        rules.__enter__()
        self.addCleanup(rules.__exit__, None, None, None)
        self.trough = fluids.trough()
        fluids.fluid(self.trough, "EFFECTOR")
        self.ball = fluids.ball(radius=0.12, at=(-0.85, 0, 1.3))
        self.flow = fluids.fluid(self.ball, "FLOW")
        self.flow.flow_type, self.flow.flow_behavior = "LIQUID", "INFLOW"
        self.box = fluids.cube(size=(3.4, 1.6, 1.8), at=(-0.2, 0, 0.9))
        self.domain = fluids.liquid_domain(self.box)

    def ask(self, rule, **more):
        bpy.context.view_layer.update()
        result = checker.check_now(bpy.context, {"rule": rule, **more})
        self.place = result[2]
        return result[:2]

    def good(self, rule, **more):
        self.assertEqual(self.ask(rule, **more), (True, ""))

    def bad(self, words, rule, place=True, **more):
        ok, detail = self.ask(rule, **more)
        self.assertFalse(ok)
        self.assertIn(words, detail)
        self.assertEqual(self.place is not None, place)

    def water(self, points=None, frames=None):
        bpy.context.view_layer.update()
        fluids.write_cache(self.box, pool() if points is None else points, frames)

    def test_domain(self):
        self.good("fluid_domain", holds=["Trough"])
        self.trough.location.x = 1
        self.bad("sticks out", "fluid_domain", holds=["Trough"])
        self.trough.location.x = 0
        self.bad('No object named "Pipe"', "fluid_domain", place=False, holds=["Pipe"])
        self.domain.domain_type = "GAS"
        self.bad("is Gas, needs Liquid", "fluid_domain")
        self.good("fluid_domain", kind="GAS")
        self.box.scale.z = 0
        self.bad("no size", "fluid_domain", kind="GAS")
        bpy.data.objects.remove(self.box)
        self.bad("no fluid domain", "fluid_domain", place=False)

    def test_domain_turned_and_applied(self):
        for obj in (self.trough, self.ball, self.box):
            obj.rotation_euler.z = 1
        self.good("fluid_domain", holds=["Trough"])
        self.trough.location.z = -0.1
        self.bad("sticks out", "fluid_domain", holds=["Trough"])

    def test_two_domains(self):
        bpy.context.scene.collection.objects.link(self.box.copy())
        self.bad("There are 2 domains", "fluid_domain")

    def test_flow(self):
        self.good("fluid_flow")
        self.ball.hide_set(True)
        self.ball.hide_render = True
        self.good("fluid_flow")
        self.ball.hide_viewport = True
        self.bad("switched off", "fluid_flow")
        self.ball.hide_viewport = False
        self.flow.flow_behavior = "GEOMETRY"
        self.bad("only once", "fluid_flow")
        self.good("fluid_flow", behaviors=["GEOMETRY", "INFLOW"])
        self.flow.flow_behavior, self.flow.use_inflow = "INFLOW", False
        self.bad("Use Flow", "fluid_flow")
        self.flow.use_inflow = True
        self.ball.location.x = 5
        self.bad("outside of", "fluid_flow")
        self.ball.location.x = 0
        self.flow.flow_type = "FIRE"
        self.bad("is Fire, needs Liquid", "fluid_flow")
        bpy.data.objects.remove(self.ball)
        self.bad("Nothing gives off water", "fluid_flow", place=False)

    def test_a_drain_may_be_there_too(self):
        drain = fluids.fluid(fluids.ball("Drain", at=(0.9, 0, 0.5)), "FLOW")
        drain.flow_type, drain.flow_behavior = "LIQUID", "OUTFLOW"
        self.good("fluid_flow")
        self.flow.flow_behavior = "OUTFLOW"
        self.bad("Outflow", "fluid_flow")

    def test_effector(self):
        self.good("fluid_effector", name="Trough")
        settings = fluids.settings(self.trough)
        settings.effector_type = "GUIDE"
        self.bad("Guide", "fluid_effector", name="Trough")
        settings.effector_type, settings.use_effector = "COLLISION", False
        self.bad("Use Effector", "fluid_effector", name="Trough")
        self.trough.modifiers[0].show_viewport = False
        self.bad("switched off", "fluid_effector", name="Trough")
        self.trough.modifiers.clear()
        self.bad("goes right through", "fluid_effector", name="Trough")
        fluids.fluid(self.trough, "FLOW")
        self.bad("is Flow, needs Effector", "fluid_effector", name="Trough")
        self.bad("No object named", "fluid_effector", name="Tub", place=False)

    def test_size(self):
        self.good("fluid_size")
        for divisions, words in ((31, "thinner than its cells"), (97, "far too long")):
            self.domain.resolution_max = divisions
            self.bad(words, "fluid_size")
        self.domain.resolution_max, self.domain.cache_frame_end = 32, 39
        self.bad("39 frames long", "fluid_size")

    def test_baked(self):
        self.bad("Click Bake All", "fluid_baked")
        self.domain.cache_type = "REPLAY"
        self.bad("let it play to the end", "fluid_baked")
        self.water()
        self.good("fluid_baked")
        self.water(frames=range(1, 31))
        self.bad("30 of 60 frames. Frame 31", "fluid_baked")
        self.water()
        self.domain.use_mesh = False
        self.bad("only points", "fluid_baked")

    def test_baked_somewhere_else(self):
        self.domain.cache_directory = tempfile.mkdtemp()
        self.water()
        self.bad("not beside your .blend", "fluid_baked")
        (self.folder / "deep").mkdir()
        self.domain.cache_directory = "//deep/cache"
        self.water()
        self.good("fluid_baked")

    def test_stays(self):
        self.bad("not baked yet", "liquid_stays", name="Trough", place=False)
        self.water()
        self.good("liquid_stays", name="Trough", full=0.5)
        began = time.time()
        self.ask("liquid_stays", name="Trough")
        self.assertLess(time.time() - began, 1)
        self.water(pool(0.45))
        self.bad("full. It must be 50% full", "liquid_stays", name="Trough", full=0.5)
        self.water(np.vstack([pool(), pool(0.02, 1.5, 0.7)]))
        self.bad("outside of", "liquid_stays", name="Trough")
        self.water(np.vstack([pool(), pool(0.02)]))
        self.bad("outside of", "liquid_stays", name="Trough")
        self.water(pool(0.6, wide=0.3))
        self.bad("does not cover the floor", "liquid_stays", name="Trough")
        self.water(np.empty((0, 3)))
        self.bad("no water at all", "liquid_stays", name="Trough", place=False)
        # In Edit Mode too.
        self.water()
        fluids.facts.click(self.trough)
        bpy.ops.object.mode_set(mode="EDIT")
        self.good("liquid_stays", name="Trough")

    def test_stays_when_all_is_turned_and_resized(self):
        turn = 0.7
        for obj in (self.trough, self.box):
            obj.rotation_euler.z = turn
        self.box.location = (0, 0, 0.9)
        points = pool()
        c, s = np.cos(turn), np.sin(turn)
        self.water(np.stack([points[:, 0] * c - points[:, 1] * s, points[:, 0] * s + points[:, 1] * c, points[:, 2]], 1))
        self.good("liquid_stays", name="Trough", full=0.5)

    def test_no_hollow(self):
        self.water()
        self.trough.rotation_euler.x = np.pi
        self.bad("no hollow", "liquid_stays", name="Trough")

    def test_broken_file(self):
        self.water()
        for file in (Path(fluid_rules._folder(self.domain)) / "mesh").iterdir():
            file.write_bytes(b"no water")
        self.assertFalse(self.ask("liquid_stays", name="Trough")[0])

    def test_look(self):
        self.bad("has no material", "liquid_look")
        material = bpy.data.materials.new("Water")
        self.box.data.materials.append(material)
        shader = material.node_tree.nodes["Principled BSDF"]
        self.bad("dull", "liquid_look", place=False)
        shader.inputs["Roughness"].default_value = 0.05
        self.bad("gray", "liquid_look", place=False)
        shader.inputs["Base Color"].default_value = (0.02, 0.1, 0.2, 1)
        self.good("liquid_look")
        shader.inputs["Base Color"].default_value = (1, 1, 1, 1)
        shader.inputs["Transmission Weight"].default_value = 1
        self.good("liquid_look")
        tree = material.node_tree
        glass = tree.nodes.new("ShaderNodeBsdfGlass")
        tree.links.new(glass.outputs[0], tree.nodes["Material Output"].inputs["Surface"])
        self.good("liquid_look")


@unittest.skipUnless(importlib.util.find_spec("openvdb"), "needs the whole Blender, the bpy module can't bake")
class RealBakeTests(unittest.TestCase):
    def test_a_real_bake(self):
        scenes.reset()
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / "work.blend"))
        fluids.fluid(fluids.trough(), "EFFECTOR")
        flow = fluids.fluid(fluids.ball(radius=0.15, at=(-0.5, 0, 1.3)), "FLOW")
        flow.flow_type, flow.flow_behavior = "LIQUID", "INFLOW"
        box = fluids.cube(size=(3, 1.6, 1.8), at=(0, 0, 0.9))
        fluids.liquid_domain(box, 32, 20)
        self.assertIn("Nothing is baked", fluid_rules.fluid_baked(bpy.context)[1])
        fluids.bake(box)
        self.assertEqual(fluid_rules.fluid_baked(bpy.context), (True, ""))
        bpy.context.scene.frame_set(20)
        shown = box.evaluated_get(bpy.context.evaluated_depsgraph_get())
        real = fluid_rules._moved(fluid_rules._points(shown.data.vertices), box.matrix_world)
        self.assertLess(np.abs(real - fluid_rules._last_water(bpy.context)).max(), 1e-4)
        bpy.ops.fluid.free_all()
        self.assertIn("Nothing is baked", fluid_rules.fluid_baked(bpy.context)[1])


if __name__ == "__main__":
    unittest.main()
