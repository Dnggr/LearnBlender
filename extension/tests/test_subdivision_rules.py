"""Tests of the rules for a Subdivision Surface modifier: lesson 2-09."""

import unittest
from math import radians

import bmesh
import bpy
from mathutils import Matrix

import scenes
from blearn import checker, rules

OK = (True, "")
NAME = "Stone"
SIZE = (1.2, 0.4, 0.4)
X, Y, Z = 0, 1, 2


def make_block(cuts=(), levels=2, name=NAME, smooth=True):
    """A block of 1.2 by 0.4 by 0.4 m that stands on the grid, with lines cut around it and the modifier on it.

    `cuts` holds an axis and a place for each line. Without `levels` there is no modifier.
    """
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        vert.co = (vert.co.x * SIZE[X], vert.co.y * SIZE[Y], (vert.co.z + 0.5) * SIZE[Z])
    for axis, at in cuts:
        place, normal = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
        place[axis], normal[axis] = at, 1.0
        bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=place, plane_no=normal)
    for face in bm.faces:
        face.smooth = smooth
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = scenes.add_object(name, mesh)
    bpy.context.view_layer.objects.active = obj
    if levels is not None:
        modifier = obj.modifiers.new("Subdivision", "SUBSURF")
        modifier.levels = levels
        modifier.render_levels = max(levels, 2)
    bpy.context.view_layer.update()
    return obj


def flat_stone(gap=0.05, **options):
    """Lines close to the top and to the underside: a stone that is flat there and round at its sides."""
    return make_block(((Z, gap), (Z, SIZE[Z] - gap)), **options)


def log(gap=0.06, **options):
    """Lines close to the two ends: a log that lies along x."""
    return make_block(((X, -0.6 + gap), (X, 0.6 - gap)), **options)


class SubdivisionRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def modifier(self, **options):
        return rules.subdivision_modifier(bpy.context, NAME, **options)

    def tight(self, axis="Z", **options):
        return rules.tight_ends(bpy.context, NAME, axis=axis, **options)

    def round(self, axis="Z", **options):
        return rules.round_sides(bpy.context, NAME, axis=axis, **options)

    def update(self):
        bpy.context.view_layer.update()

    # The modifier.

    def test_modifier_as_ctrl_2_leaves_it_passes(self):
        make_block()
        self.assertEqual(self.modifier(), OK)

    def test_modifier_missing_or_of_another_kind(self):
        block = make_block(levels=None)
        missing = (False, f'"{NAME}" has no Subdivision Surface modifier')
        self.assertEqual(self.modifier(), missing)
        block.modifiers.new("Bevel", "BEVEL")
        self.assertEqual(self.modifier(), missing)
        block.modifiers.new("Multires", "MULTIRES")
        self.assertEqual(self.modifier(), missing)

    def test_modifier_doubled(self):
        block = make_block()
        block.modifiers.new("Subdivision.001", "SUBSURF")
        self.assertEqual(
            self.modifier(),
            (False, f'"{NAME}" has 2 Subdivision Surface modifiers, needs 1. Click the X in the top row of a panel you don\'t need'),
        )
        block.modifiers.remove(block.modifiers[-1])
        self.assertEqual(self.modifier(), OK)

    def test_another_modifier_beside_it_is_fine(self):
        make_block().modifiers.new("Bevel", "BEVEL")
        self.assertEqual(self.modifier(), OK)

    def test_modifier_levels(self):
        block = make_block()
        subdivision = block.modifiers[0]
        for levels, render, expected in (
            (0, 2, "Levels Viewport is 0, needs 2 to 3. Set it to 2 in the panel of the Subdivision Surface modifier"),
            (1, 2, "Levels Viewport is 1, needs 2 to 3. Set it to 2 in the panel of the Subdivision Surface modifier"),
            (2, 2, ""),
            (2, 3, ""),
            (3, 3, ""),
            (
                3,
                2,
                "Render is 2 and Levels Viewport is 3, so a rendered picture would be rougher than what you see. "
                "Set Render to 3 in the panel of the Subdivision Surface modifier",
            ),
            (
                4,
                4,
                "Levels Viewport is 4, needs 2 to 3. More only makes Blender slow. "
                "Set it to 2 in the panel of the Subdivision Surface modifier",
            ),
            (
                6,
                6,
                "Levels Viewport is 6, needs 2 to 3. More only makes Blender slow. "
                "Set it to 2 in the panel of the Subdivision Surface modifier",
            ),
            (
                2,
                5,
                "Render is 5, needs 2 like Levels Viewport. More only makes a render slow. "
                "Set Render to 2 in the panel of the Subdivision Surface modifier",
            ),
            (2, 0, "Render is 0 and Levels Viewport is 2, so a rendered picture would be rougher than what you see. "
                   "Set Render to 2 in the panel of the Subdivision Surface modifier"),
        ):
            with self.subTest(levels=levels, render=render):
                subdivision.levels, subdivision.render_levels = levels, render
                self.assertEqual(self.modifier(), (expected == "", expected))
        subdivision.levels = subdivision.render_levels = 1
        self.assertEqual(self.modifier(min_levels=1, max_levels=1), OK)
        subdivision.levels = 2
        self.assertEqual(
            self.modifier(min_levels=1, max_levels=1),
            (False, "Levels Viewport is 2, needs 1. More only makes Blender slow. "
                    "Set it to 1 in the panel of the Subdivision Surface modifier"),
        )

    def test_modifier_switched_off_or_simple(self):
        for setting, value, back, expected in (
            ("show_viewport", False, True, "The Subdivision Surface modifier is switched off in the viewport. "
                                           "Click the icon called Realtime in the top row of its panel"),
            ("show_in_editmode", False, True, "The Subdivision Surface modifier is switched off in Edit Mode. "
                                              "Click the icon called Edit Mode in the top row of its panel"),
            ("subdivision_type", "SIMPLE", "CATMULL_CLARK", "The Subdivision Surface modifier is set to Simple, which cuts "
                                                            "the faces but rounds nothing. Click Catmull-Clark at the top of its panel"),
        ):
            with self.subTest(setting=setting):
                scenes.reset()
                subdivision = make_block().modifiers[0]
                setattr(subdivision, setting, value)
                self.assertEqual(self.modifier(), (False, expected))
                setattr(subdivision, setting, back)
                self.assertEqual(self.modifier(), OK)

    def test_modifier_rule_needs_a_mesh(self):
        self.assertEqual(self.modifier(), (False, f'No object named "{NAME}" in this scene'))
        scenes.add_object(NAME)
        self.assertEqual(self.modifier()[0], False)

    # Shading and the number of faces.

    def test_shaded_smooth(self):
        block = make_block()
        self.assertEqual(rules.shaded_smooth(bpy.context, NAME), OK)
        block.data.polygons[0].use_smooth = False
        self.assertEqual(rules.shaded_smooth(bpy.context, NAME), (False, f'Some faces of "{NAME}" are shaded flat and the others smooth'))
        for face in block.data.polygons:
            face.use_smooth = False
        self.assertEqual(
            rules.shaded_smooth(bpy.context, NAME), (False, f'"{NAME}" is shaded flat, so each small face of its surface shows')
        )

    def test_shade_smooth_operator_passes_and_shade_flat_fails(self):
        block = make_block(smooth=False)
        block.select_set(True)
        bpy.ops.object.shade_smooth()
        self.assertEqual(rules.shaded_smooth(bpy.context, NAME), OK)
        bpy.ops.object.shade_flat()
        self.assertFalse(rules.shaded_smooth(bpy.context, NAME)[0])

    def test_faces_at_most(self):
        flat_stone()
        self.assertEqual(rules.faces_at_most(bpy.context, NAME, count=14), OK)
        self.assertEqual(
            rules.faces_at_most(bpy.context, NAME, count=13),
            (False, f'The mesh of "{NAME}" has more than 13 faces. Under a Subdivision Surface modifier a mesh needs only a few'),
        )

    def test_faces_at_most_counts_the_mesh_and_not_what_the_modifier_makes(self):
        block = flat_stone()
        self.assertEqual(rules.faces_at_most(bpy.context, NAME, count=48), OK)
        bpy.ops.object.modifier_apply(modifier=block.modifiers[0].name)
        self.assertEqual(len(block.data.polygons), 224)
        self.assertFalse(rules.faces_at_most(bpy.context, NAME, count=48)[0])

    # The shape.

    def test_a_stone_with_lines_close_to_top_and_underside_is_tight_there_and_round_at_its_sides(self):
        for levels in (2, 3):
            for gap in (0.02, 0.03, 0.05, 0.07):
                with self.subTest(levels=levels, gap=gap):
                    scenes.reset()
                    flat_stone(gap, levels=levels)
                    self.assertEqual(self.tight(), OK)
                    self.assertEqual(self.round(), OK)

    def test_without_lines_both_ends_are_round(self):
        make_block()
        both = 'The {} and the {} of "Stone" are still round, without a tight edge'
        self.assertEqual(self.tight(), (False, both.format("underside", "top")))
        self.assertEqual(self.tight("X"), (False, both.format("left end", "right end")))
        self.assertEqual(self.tight("Y"), (False, both.format("front", "back")))
        self.assertEqual(self.round(), OK)

    def test_one_line_leaves_the_other_end_round(self):
        make_block(((Z, 0.35),))
        self.assertEqual(self.tight(), (False, 'The underside of "Stone" is still round, without a tight edge'))
        scenes.reset()
        make_block(((Z, 0.05),))
        self.assertEqual(self.tight(), (False, 'The top of "Stone" is still round, without a tight edge'))

    def test_lines_far_from_the_ends_leave_them_round(self):
        for gap in (0.1, 0.133, 0.18):
            with self.subTest(gap=gap):
                scenes.reset()
                flat_stone(gap)
                self.assertFalse(self.tight()[0])

    def test_lines_round_another_axis_do_not_count(self):
        log()
        self.assertFalse(self.tight()[0])
        self.assertEqual(self.tight("X"), OK)
        self.assertEqual(self.round("X"), OK)
        self.assertEqual(
            self.round(), (False, 'Seen from above, "Stone" has corners, but it should be round all the way around')
        )

    def test_lines_round_every_axis_make_a_box_with_corners(self):
        make_block(((X, -0.55), (X, 0.55), (Y, -0.15), (Y, 0.15), (Z, 0.05), (Z, 0.35)))
        for axis, where in (("X", "the side"), ("Y", "the front"), ("Z", "above")):
            self.assertEqual(self.tight(axis), OK)
            self.assertEqual(
                self.round(axis), (False, f'Seen from {where}, "Stone" has corners, but it should be round all the way around')
            )

    def test_a_line_that_holds_one_end_makes_corners_there(self):
        # Seen from above it is a bullet: round at one end, square at the other.
        for at in (0.55, -0.5):
            with self.subTest(at=at):
                scenes.reset()
                make_block(((X, at), (Z, 0.05), (Z, 0.35)))
                self.assertFalse(self.round()[0])

    def test_a_line_in_the_middle_leaves_the_stone_round(self):
        for cut in ((X, 0.0), (X, 0.2), (Y, 0.0), (Y, 0.05)):
            with self.subTest(cut=cut):
                scenes.reset()
                make_block((cut, (Z, 0.05), (Z, 0.35)))
                self.assertEqual(self.round(), OK)

    def test_a_plain_box_has_corners(self):
        make_block(levels=None)
        self.assertEqual(self.tight(), OK)
        self.assertFalse(self.round()[0])
        # At level 0 the modifier changes nothing.
        scenes.reset()
        make_block(levels=0)
        self.assertFalse(self.round()[0])

    def test_a_bevel_or_a_crease_holds_an_edge_as_well_as_a_line(self):
        block = make_block()
        bm = bmesh.new()
        bm.from_mesh(block.data)
        rims = [edge for edge in bm.edges if abs(edge.verts[0].co.z - edge.verts[1].co.z) < 1e-6]
        bmesh.ops.bevel(bm, geom=rims, offset=0.03, segments=1, affect="EDGES", profile=0.5)
        bm.to_mesh(block.data)
        bm.free()
        self.update()
        self.assertEqual(self.tight(), OK)
        self.assertEqual(self.round(), OK)

        scenes.reset()
        block = make_block()
        bm = bmesh.new()
        bm.from_mesh(block.data)
        crease = bm.edges.layers.float.new("crease_edge")
        for edge in bm.edges:
            if abs(edge.verts[0].co.z - edge.verts[1].co.z) < 1e-6:
                edge[crease] = 1.0
        bm.to_mesh(block.data)
        bm.free()
        self.update()
        self.assertEqual(self.tight(), OK)
        self.assertEqual(self.round(), OK)

    def test_shape_rules_do_not_care_where_the_object_is_or_how_large(self):
        stone = flat_stone()
        stone.location, stone.scale = (3, -2, 1), (2, 0.7, 1.5)
        stone.rotation_euler = (radians(20), radians(-35), radians(70))
        self.update()
        self.assertEqual(self.tight(), OK)
        self.assertEqual(self.round(), OK)
        scenes.bake(stone, Matrix.Diagonal((1.5, 2, 0.5, 1)))
        self.update()
        self.assertEqual(self.tight(), OK)
        self.assertEqual(self.round(), OK)

    def test_a_stone_turned_in_edit_mode_is_still_round(self):
        stone = flat_stone()
        scenes.bake(stone, Matrix.Rotation(radians(30), 4, "Z"))
        self.update()
        self.assertEqual(self.tight(), OK)
        self.assertEqual(self.round(), OK)
        # A box that is turned the same way still has its corners.
        scenes.reset()
        box = make_block(levels=None)
        scenes.bake(box, Matrix.Rotation(radians(30), 4, "Z"))
        self.update()
        self.assertFalse(self.round()[0])

    def test_shape_rules_see_the_same_in_edit_mode(self):
        flat_stone()
        bpy.ops.object.mode_set(mode="EDIT")
        try:
            self.assertEqual(self.tight(), OK)
            self.assertEqual(self.round(), OK)
            self.assertEqual(self.modifier(), OK)
            self.assertEqual(rules.shaded_smooth(bpy.context, NAME), OK)
            self.assertEqual(rules.faces_at_most(bpy.context, NAME, count=48), OK)
        finally:
            bpy.ops.object.mode_set(mode="OBJECT")

    def test_shape_rules_need_something_with_a_size(self):
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.0)
        mesh = bpy.data.meshes.new(NAME)
        bm.to_mesh(mesh)
        bm.free()
        scenes.add_object(NAME, mesh)
        self.update()
        self.assertEqual(self.tight(), (False, f'"{NAME}" is flat, so it has no ends to look at'))
        self.assertEqual(self.round("X"), (False, f'"{NAME}" is flat, so it has no sides to look at'))

    def test_rules_never_change_the_scene(self):
        stone = flat_stone()
        before = ([tuple(vert.co) for vert in stone.data.vertices], len(bpy.data.meshes), stone.mode)
        for rule in (rules.subdivision_modifier, rules.shaded_smooth, rules.tight_ends, rules.round_sides):
            rule(bpy.context, NAME)
        rules.faces_at_most(bpy.context, NAME, count=48)
        self.assertEqual(([tuple(vert.co) for vert in stone.data.vertices], len(bpy.data.meshes), stone.mode), before)

    def test_the_checker_knows_the_rules(self):
        for rule in ("subdivision_modifier", "shaded_smooth", "faces_at_most", "tight_ends", "round_sides"):
            self.assertIn(rule, rules.RULES)
        flat_stone()
        lesson = {
            "checks": [
                {"rule": "subdivision_modifier", "label": "a", "name": NAME, "hint": "h"},
                {"rule": "tight_ends", "label": "b", "name": NAME, "axis": "X", "hint": "h"},
            ]
        }
        results = checker.run_checks(bpy.context, lesson)
        self.assertEqual([result["ok"] for result in results], [True, False])
