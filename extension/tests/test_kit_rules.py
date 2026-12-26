"""Tests of the rules about a modular kit: one right scene and several wrong ones for each rule."""

import math
import unittest

import bmesh
import bpy
from mathutils import Matrix

import scenes
from blearn import checker, show_me

LOW, PILLAR = "LowWall", "Pillar"


def piece(name, size, corner=(0, 0, 0), detail=True):
    """A box with its origin at `corner` of it, from 0 to 1 along each axis, and with a sunken top."""
    obj = scenes.make_box(size=size, name=name)
    obj.data.transform(Matrix.Translation([length * (0.5 - part) for length, part in zip(size, corner)]))
    if detail:

        def sink(bm):
            top = max(bm.faces, key=lambda face: face.calc_center_median().z)
            bmesh.ops.inset_region(bm, faces=[top], thickness=0.1)
            bmesh.ops.translate(bm, verts=top.verts, vec=(0, 0, -0.05))

        _edit(obj, sink)
    return obj


def _edit(obj, change):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    change(bm)
    bm.to_mesh(obj.data)
    bm.free()


def linked(obj, at, turn=0):
    other = bpy.data.objects.new(obj.name, obj.data)
    other.location, other.rotation_euler.z = at, math.radians(turn)
    bpy.context.scene.collection.objects.link(other)
    return other


def run(gap=0.0):
    """Pillar, low wall, pillar, low wall, pillar."""
    pillar, low = piece(PILLAR, (1, 1, 3)), piece(LOW, (3, 1, 1))
    low.location.x = 1 + gap
    return pillar, low, linked(pillar, (4, 0, 0)), linked(low, (5, 0, 0)), linked(pillar, (8, 0, 0))


class KitRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def check(self, rule, detail="", shows=None, **options):
        """In Object Mode and in Edit Mode the rule says the same, and Show me selects `shows`."""
        bpy.context.view_layer.update()
        for mode in ("OBJECT", "EDIT"):
            bpy.context.view_layer.objects.active = next(obj for obj in bpy.context.scene.objects if obj.type == "MESH" and obj.visible_get())
            bpy.ops.object.mode_set(mode=mode)
            with self.subTest(rule, mode=mode):
                ok, found, place = checker.check_now(bpy.context, {"rule": rule, **options})
                self.assertEqual((ok, found), (not detail, detail))
                self.assertEqual(set(place.objects) if place else set(), set(shows or ()))
            bpy.ops.object.mode_set(mode="OBJECT")
        if shows:
            self.assertEqual(show_me.show(bpy.context, {"rule": rule, **options})[0], "INFO")

    def test_size(self):
        low = piece(LOW, (3, 1, 1))
        size = {"name": LOW, "size": [3, 1, 1]}
        self.check("kit_size", **size)
        self.check("kit_size", f'"{LOW}" is 3 x 1 x 1 m, needs 3 x 1 x 2 m', {LOW}, name=LOW, size=[3, 1, 2])
        low.data.transform(Matrix.Rotation(math.radians(90), 4, "Z"))
        self.check("kit_size", **size)
        low.scale.z = 1.5
        self.check("kit_size", f'"{LOW}" is 1 x 3 x 1.5 m, needs 3 x 1 x 1 m', {LOW}, **size)

    def test_size_counts_the_modifiers(self):
        low = piece(LOW, (1.5, 1, 1))
        mirror = low.modifiers.new("Mirror", "MIRROR")
        self.check("kit_size", name=LOW, size=[3, 1, 1])
        mirror.show_viewport = False
        self.check("kit_size", f'"{LOW}" is 1.5 x 1 x 1 m, needs 3 x 1 x 1 m', {LOW}, name=LOW, size=[3, 1, 1])

    def test_origin(self):
        for corner in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)):
            scenes.reset()
            piece(PILLAR, (1, 1, 3), corner)
            self.check("kit_origin", name=PILLAR)
        for corner, words in (
            ((0.5, 0.5, 0.5), "is 1.5 m above its underside, needs a bottom corner"),
            ((0, 0, 1), "is 3 m above its underside, needs a bottom corner"),
            ((0.5, 0.5, 0), "is at the height of its underside, but 0.5 m away from the nearest corner"),
            ((0.5, 0, 0), "is at the height of its underside, but 0.5 m away from the nearest corner"),
        ):
            scenes.reset()
            piece(PILLAR, (1, 1, 3), corner)
            self.check("kit_origin", f'The origin of "{PILLAR}" {words}', {PILLAR}, name=PILLAR)

    def test_scale_of_every_copy(self):
        parts = run()
        self.check("kit_scale", names=[LOW, PILLAR])
        parts[2].scale.z = 2
        self.check("kit_scale", f'"{parts[2].name}" has the scale (1, 1, 2), needs 1 along each axis', {parts[2].name}, names=[LOW, PILLAR])

    def test_copies(self):
        pillar, low, *others = run()
        self.check("kit_copies", name=PILLAR, count=3)
        self.check("kit_copies", f'"{LOW}" is there 2 times, needs 3 with its linked copies', name=LOW, count=3)
        others[0].hide_set(True)
        self.check("kit_copies", f'"{others[0].name}" is hidden, so it does not count. Press Alt + H in Object Mode', name=PILLAR, count=3)
        others[0].hide_set(False)
        others[0].data = pillar.data.copy()
        self.check("kit_copies", f'"{others[0].name}" looks like "{PILLAR}", but it has a mesh of its own', {others[0].name}, name=PILLAR, count=2)
        for other in others:
            bpy.data.objects.remove(other)
        self.check("kit_copies", f'"{LOW}" is there once, needs 2 with its linked copies', name=LOW, count=2)

    def test_a_pillar_that_lies_down_is_another_piece(self):
        """With the same panel at the front, a low wall of 3 x 1 x 1 m is a pillar of 1 x 1 x 3 m turned on its side."""
        pillar = piece(PILLAR, (1, 1, 3), detail=False)
        low = piece(LOW, (3, 1, 1), detail=False)
        low.location.x = 1
        self.check("kit_copies", name=PILLAR, count=1)
        pillar.data = bpy.data.objects[LOW].data.copy()
        self.check("kit_copies", f'"{LOW}" looks like "{PILLAR}", but it has a mesh of its own', {LOW}, name=PILLAR, count=1)

    def test_detail(self):
        piece(PILLAR, (1, 1, 3), detail=False)
        self.check("kit_detail", f'"{PILLAR}" is still a plain box', {PILLAR}, name=PILLAR)
        _edit(bpy.data.objects[PILLAR], lambda bm: bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True))
        self.check("kit_detail", f'"{PILLAR}" is still a plain box', {PILLAR}, name=PILLAR)
        scenes.reset()
        piece(PILLAR, (1, 1, 3))
        self.check("kit_detail", name=PILLAR)

    def test_on_the_grid(self):
        parts = run()
        grid = {"names": [LOW, PILLAR], "step": 1}
        self.check("kit_on_grid", **grid)
        parts[3].location.x = 5.25
        self.check("kit_on_grid", f'"{parts[3].name}" is 0.25 m beside a line of the grid along X', {parts[3].name}, **grid)
        parts[3].location.x, parts[3].rotation_euler.z = 5, math.radians(12)
        self.check("kit_on_grid", f'"{parts[3].name}" is turned by 12° from the grid, needs quarter turns', {parts[3].name}, **grid)
        parts[3].rotation_euler.z = math.radians(-90)
        self.check("kit_on_grid", **grid)
        # The origin and a wrong size have checks of their own.
        scenes.reset()
        piece(PILLAR, (1, 1, 2.7), (0.5, 0.5, 0.5)).location = (0.5, 0.5, 1.35)
        self.check("kit_on_grid", names=[PILLAR], step=1)

    def test_pieces_meet(self):
        parts = run()
        kit = {"names": [LOW, PILLAR]}
        self.check("kit_fits", **kit)
        parts[1].location.x = 1.03
        both = {parts[1].name, parts[2].name}
        self.check("kit_fits", f'"{LOW}" and "{parts[2].name}" overlap by 0.03 m', both, **kit)
        parts[1].location.x = 0.97
        self.check("kit_fits", f'"{LOW}" and "{PILLAR}" overlap by 0.03 m', {LOW, PILLAR}, **kit)
        parts[1].location.x = 1
        parts[4].location.x = 8.1
        self.check("kit_fits", f'There is a gap of 0.1 m between "{parts[3].name}" and "{parts[4].name}"', {parts[3].name, parts[4].name}, **kit)
        parts[4].location.x = 12
        self.check("kit_fits", f'"{parts[4].name}" touches no other piece with a side', {parts[4].name}, **kit)
        parts[4].location.x = 4
        self.check("kit_fits", f'"{parts[2].name}" and "{parts[4].name}" are in the same place', {parts[2].name, parts[4].name}, **kit)
        parts[4].location.x, parts[4].rotation_euler.z = 8, math.radians(30)
        self.check("kit_fits", f'"{parts[4].name}" is turned by 30° from the grid, so its sides can\'t meet another piece', {parts[4].name}, **kit)

    def test_a_run_may_turn_a_corner(self):
        parts = run()
        parts[3].location, parts[3].rotation_euler.z = (5, 1, 0), math.radians(90)
        parts[4].location = (4, 4, 0)
        self.check("kit_fits", names=[LOW, PILLAR])
        self.check("kit_on_grid", names=[LOW, PILLAR], step=1)
        self.check("kit_between", name=LOW, other=PILLAR)

    def test_two_groups(self):
        parts = run()
        for part in parts[:2]:
            part.location.y = 5
        self.check("kit_fits", "The pieces are in 2 groups that do not touch each other", {PILLAR, LOW}, names=[LOW, PILLAR])

    def test_between(self):
        parts = run()
        self.check("kit_between", name=LOW, other=PILLAR)
        parts[1].location.x = 1.1
        self.check("kit_between", name=LOW, other=PILLAR)
        parts[1].location.x = 1
        parts[4].location.x = -1
        self.check("kit_between", f'"{parts[3].name}" has no "{PILLAR}" at one of its ends', {parts[3].name}, name=LOW, other=PILLAR)

    def test_nothing_there(self):
        piece(PILLAR, (1, 1, 3))
        missing = f'No object named "{LOW}" in this scene'
        for rule, options in (
            ("kit_size", {"name": LOW, "size": [1, 1, 1]}),
            ("kit_origin", {"name": LOW}),
            ("kit_scale", {"names": [LOW, PILLAR]}),
            ("kit_copies", {"name": LOW, "count": 1}),
            ("kit_detail", {"name": LOW}),
            ("kit_on_grid", {"names": [LOW, PILLAR], "step": 1}),
            ("kit_fits", {"names": [LOW, PILLAR]}),
            ("kit_between", {"name": LOW, "other": PILLAR}),
        ):
            self.check(rule, missing, **options)
        self.check("kit_fits", "There is only one piece, so nothing can meet", names=[PILLAR])


if __name__ == "__main__":
    unittest.main()
