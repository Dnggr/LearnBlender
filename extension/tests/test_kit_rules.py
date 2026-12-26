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


def cutter(at, size, round=False, name="Cutter"):
    """A box, or a cylinder that lies along Y."""
    obj = scenes.make_box(size=(1, 1, 1), name=name)
    if round:
        turn = Matrix.Rotation(math.radians(90), 3, "X")
        _edit(obj, lambda bm: (bm.clear(), bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.5, radius2=0.5, depth=1, matrix=turn.to_4x4())))
    obj.data.transform(Matrix.Diagonal((*size, 1)))
    obj.location, obj.hide_render = at, True
    return obj


def cut_wall(*cutters, name="Wall"):
    """A wall of 4 x 1 x 6 m with a Boolean modifier for each cutter."""
    wall = piece(name, (4, 1, 6), detail=False)
    for obj in cutters:
        modifier = wall.modifiers.new("Boolean", "BOOLEAN")
        modifier.object = obj
    return wall


def tower():
    """Two slits of 0.2 x 1.6 m and a round window of 1.2 m."""
    slits = [cutter((x, 0.5, 2), (0.2, 2, 1.6), name="Slit") for x in (1, 3)]
    return cut_wall(*slits, cutter((2, 0.5, 4.4), (1.2, 2, 1.2), round=True, name="Window"))


def apply_all(obj):
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    obj.modifiers.clear()
    obj.data = mesh


def run(gap=0.0):
    """Pillar, low wall, pillar, low wall, pillar."""
    pillar, low = piece(PILLAR, (1, 1, 3)), piece(LOW, (3, 1, 1))
    low.location.x = 1 + gap
    return pillar, low, linked(pillar, (4, 0, 0)), linked(low, (5, 0, 0)), linked(pillar, (8, 0, 0))


class KitRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def check(self, rule, detail="", shows=None, modes=("OBJECT", "EDIT"), **options):
        """In Object Mode and in Edit Mode the rule says the same, and Show me selects `shows`."""
        bpy.context.view_layer.update()
        for mode in modes:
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
        # A panel that went out and back again until it lies flat with its side shows nothing.
        scenes.reset()
        piece(PILLAR, (1, 1, 3), detail=False)

        def flush(bm):
            top = max(bm.faces, key=lambda face: face.calc_center_median().z)
            bmesh.ops.inset_individual(bm, faces=[top], thickness=0.15)
            bmesh.ops.extrude_discrete_faces(bm, faces=[top])

        _edit(bpy.data.objects[PILLAR], flush)
        self.check("kit_detail", f'"{PILLAR}" is still a plain box', {PILLAR}, name=PILLAR)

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

    def test_openings(self):
        wall = tower()
        count = {"name": "Wall", "count": 3}
        self.check("openings", modes=["OBJECT"], **count)
        bpy.context.view_layer.objects.active = wall
        self.check_in_edit_mode(wall, "openings", '"Wall" has 0 openings all the way through, needs 3. In Edit Mode the Boolean modifier does nothing. Press Tab, then check again', **count)
        self.check("openings", '"Wall" has 3 openings all the way through, needs 2', {"Wall"}, modes=["OBJECT"], name="Wall", count=2)
        apply_all(wall)
        self.check("openings", **count)
        wall.rotation_euler, wall.location = (0, 0, 0.7), (3, 4, 5)
        self.check("openings", **count)

    def check_in_edit_mode(self, obj, rule, detail, **options):
        """What the rule says while this object is the one in Edit Mode."""
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(checker.check_now(bpy.context, {"rule": rule, **options})[:2], (False, detail))
        bpy.ops.object.mode_set(mode="OBJECT")

    def test_an_opening_that_starts_at_the_ground(self):
        gate = cutter((2, 0.5, 1), (2, 2, 4))
        cut_wall(gate)
        self.check("openings", modes=["OBJECT"], name="Wall", count=1)
        gate.scale.x = 3  # as wide as the wall and more: then there is no wall around it
        self.check("openings", modes=["OBJECT"], detail='"Wall" has 0 openings all the way through, needs 1', shows={"Wall"}, name="Wall", count=1)

    def test_why_an_opening_is_missing(self):
        wall = tower()
        third = wall.modifiers[-1]
        window = third.object
        say = lambda reason: self.check("openings", f'"Wall" has 2 openings all the way through, needs 3{reason}', {"Wall"}, modes=["OBJECT"], name="Wall", count=3)
        third.object = None
        say(f'. The modifier "{third.name}" has no Object, so it cuts nothing')
        third.object = window
        third.show_viewport = False
        say(f'. The modifier "{third.name}" is switched off in the viewport')
        third.show_viewport, third.operation = True, "UNION"
        say(f'. The modifier "{third.name}" is on Union, needs Difference')
        third.operation = "DIFFERENCE"
        window.location.y = -0.5  # to the middle of the wall
        say(". A hole stops inside the wall")
        window.location.y = -5
        say("")

    def test_opening_shapes(self):
        wall = tower()
        slit = {"name": "Wall", "shape": "slit", "count": 2, "width": [0.1, 0.4], "height": 1}
        window = {"name": "Wall", "shape": "round", "width": [1, 3.5]}
        self.check("opening_shape", modes=["OBJECT"], **slit)
        self.check("opening_shape", modes=["OBJECT"], **window)
        first, _second, third = [modifier.object for modifier in wall.modifiers]
        first.scale.z = 0.5
        self.check("opening_shape", "A slit is about 0.2 m wide and 0.8 m high, needs to be at least 1 m high", {"Wall"}, modes=["OBJECT"], **slit)
        first.scale.z, first.scale.x = 1, 3
        self.check("opening_shape", "A slit is about 0.6 m wide and 1.6 m high, needs to be at most 0.4 m wide", {"Wall"}, modes=["OBJECT"], **slit)
        first.scale.x = 7
        self.check("opening_shape", '1 opening of "Wall" is a slit, much higher than wide, needs 2', {"Wall"}, modes=["OBJECT"], **slit)
        first.scale.x = 1
        third.scale = (0.5, 1, 0.5)
        self.check("opening_shape", "The round opening is about 0.6 m wide and 0.6 m high, needs to be at least 1 m wide", {"Wall"}, modes=["OBJECT"], **window)
        third.scale = (1, 1, 0.6)
        self.check("opening_shape", '0 openings of "Wall" are round, needs 1', {"Wall"}, modes=["OBJECT"], **window)

    def test_the_window_must_be_above_the_slits(self):
        wall = tower()
        window = {"name": "Wall", "shape": "round", "width": [1, 3.5], "on_top": True}
        self.check("opening_shape", modes=["OBJECT"], **window)
        first, second, third = [modifier.object for modifier in wall.modifiers]
        third.location.z, first.location.z, second.location.z = 1.2, 4, 4
        self.check("opening_shape", "The round opening is not above the other openings", {"Wall"}, modes=["OBJECT"], **window)

    def test_a_square_or_a_diamond_is_not_round(self):
        square = cutter((2, 0.5, 3), (1.5, 2, 1.5))
        cut_wall(square)
        for turn in (0, 45):
            square.rotation_euler.y = math.radians(turn)
            self.check("opening_shape", '0 openings of "Wall" are round, needs 1', {"Wall"}, modes=["OBJECT"], name="Wall", shape="round", width=[1, 3])

    def test_hidden_cutters(self):
        wall = tower()
        self.check("cutters_hidden", name="Wall")
        parts = [modifier.object for modifier in wall.modifiers]
        parts[2].hide_render = False
        self.check("cutters_hidden", '"Window" comes out in the render', {"Window"}, name="Wall")
        parts[0].hide_render = False
        self.check("cutters_hidden", '"Slit" and "Window" come out in the render', {"Slit", "Window"}, name="Wall")
        parts[1].hide_render = False
        everything = {obj.name for obj in parts}
        self.check("cutters_hidden", '"Slit" and 2 other cutters come out in the render', everything, name="Wall")
        apply_all(wall)
        shown = checker.check_now(bpy.context, {"rule": "cutters_hidden", "name": "Wall"})
        self.assertEqual((shown[0], set(shown[2].objects)), (False, everything), "a cutter that is left after Apply")
        for obj in parts:
            bpy.data.objects.remove(obj)
        self.check("cutters_hidden", name="Wall")
        # A bar in the window and a floor at the foot of the wall are part of the building.
        cutter((2, 0.5, 4.4), (1.2, 0.1, 0.1), name="Bar").hide_render = False
        cutter((2, -1, -0.1), (4, 2, 0.2), name="Floor").hide_render = False
        self.check("cutters_hidden", name="Wall")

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
            ("openings", {"name": LOW, "count": 1}),
            ("opening_shape", {"name": LOW, "shape": "round"}),
            ("cutters_hidden", {"name": LOW}),
        ):
            self.check(rule, missing, **options)
        self.check("kit_fits", "There is only one piece, so nothing can meet", names=[PILLAR])


if __name__ == "__main__":
    unittest.main()
