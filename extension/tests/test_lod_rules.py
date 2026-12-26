"""Tests of the rules about lighter copies of a model and its collision shape."""

import shutil
import tempfile
import unittest
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix

import scenes
from blearn import checker

NAMES = ["Ball_LOD0", "Ball_LOD1", "Ball_LOD2"]


def ball(name, subdivisions=4, radius=1.0, at=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=radius)
    return scenes._placed(bm, name, at)


def lighter(name, ratio, at=(0, 0, 0)):
    obj = ball(name, at=at)
    obj.modifiers.new("Decimate", "DECIMATE").ratio = ratio
    return obj


class LodRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.first = ball(NAMES[0])
        self.half = lighter(NAMES[1], 0.5)
        self.far = lighter(NAMES[2], 0.1)

    def check(self, rule, detail="", **options):
        bpy.context.view_layer.update()
        [result] = checker.run_checks(bpy.context, {"checks": [{"rule": rule, "label": "", "hint": "Do this.", **options}]})
        self.assertEqual((result["ok"], result["detail"][: len(detail)] if detail else result["detail"]), (not detail, detail))

    def edit(self, obj):
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")

    # levels_lighter

    def levels(self, detail="", at_most=(0.6, 0.2)):
        self.check("levels_lighter", detail, names=NAMES, at_most=list(at_most))

    def test_lighter_levels_pass_in_both_modes(self):
        self.levels()
        self.edit(self.first)
        self.levels()

    def test_decimate_does_nothing_in_edit_mode(self):
        self.edit(self.far)
        self.levels('"Ball_LOD2" is in Edit Mode, and Decimate does nothing there. Press Tab over the viewport')

    def test_applied_modifiers_pass(self):
        bpy.context.view_layer.objects.active = self.half
        bpy.ops.object.modifier_apply(modifier="Decimate")
        self.levels()

    def test_a_level_that_is_too_heavy(self):
        self.half.modifiers[0].ratio = 0.8
        self.levels('"Ball_LOD1" has 1024 triangles, and "Ball_LOD0" has 1280. It needs at most 768')

    def test_a_level_without_its_modifier(self):
        self.far.modifiers.clear()
        self.levels('"Ball_LOD2" has 1280 triangles')

    def test_a_modifier_that_is_off_in_the_viewport_does_not_count(self):
        self.half.modifiers[0].show_viewport = False
        self.levels('"Ball_LOD1" has 1280 triangles')

    def test_two_levels_that_are_alike(self):
        self.half.modifiers[0].ratio = 0.1
        self.levels('"Ball_LOD2" has 128 triangles, as many as "Ball_LOD1" or more')

    def test_a_missing_level(self):
        self.far.name = "Ball"
        self.levels('No object named "Ball_LOD2"')

    # same_origin

    def test_one_origin(self):
        self.check("same_origin", names=NAMES)
        self.edit(self.half)
        self.check("same_origin", names=NAMES)

    def test_a_copy_that_stands_beside(self):
        self.half.location.y = 2.5
        self.check("same_origin", '"Ball_LOD1" is 2.50 m away from "Ball_LOD0"', names=NAMES)

    def test_a_copy_that_is_turned(self):
        self.far.rotation_euler.z = 0.3
        self.check("same_origin", '"Ball_LOD2" is turned against "Ball_LOD0"', names=NAMES)

    # same_outline

    def outline(self, detail="", name=NAMES[2], within=0.06):
        self.check("same_outline", detail, name=name, target=NAMES[0], within=within)

    def test_a_light_copy_keeps_the_outline(self):
        self.outline()
        self.outline(name=NAMES[1], within=0.02)
        self.edit(self.first)
        self.outline()

    def test_copies_side_by_side_are_compared_too(self):
        self.far.location = (0, 5, 1)
        self.outline()

    def test_too_few_triangles(self):
        self.far.modifiers[0].ratio = 0.005
        self.outline('A part of "Ball_LOD0" is missing in "Ball_LOD2"')

    def test_a_copy_that_is_larger(self):
        self.far.data.transform(Matrix.Scale(1.3, 4))
        self.outline('A corner of "Ball_LOD2" is 0.3')

    def test_another_model(self):
        bpy.data.objects.remove(self.far)
        scenes.make_box(name=NAMES[2], size=(2, 2, 2))
        self.outline('A corner of "Ball_LOD2" is 0.7')

    # convex

    def hull(self, subdivisions=2, **options):
        return ball("Ball_Collider", subdivisions, **options)

    def test_a_ball_and_a_box_are_convex(self):
        hull = self.hull()
        self.check("convex", name="Ball_Collider")
        self.edit(hull)
        self.check("convex", name="Ball_Collider")
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.data.objects.remove(hull)
        scenes.make_box(name="Ball_Collider")
        self.check("convex", name="Ball_Collider")

    def test_flipped_faces_do_not_matter(self):
        self.hull().data.flip_normals()
        self.check("convex", name="Ball_Collider")

    def test_the_hull_that_blender_makes(self):
        # Its faces with four corners are bent.
        rough = lighter("Ball_Collider", 0.08)
        bpy.context.view_layer.objects.active = rough
        bpy.ops.object.modifier_apply(modifier="Decimate")
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.convex_hull()
        self.check("convex", name="Ball_Collider")
        self.wraps()

    def test_a_part_between_two_wide_ends(self):
        waist = scenes.make_cylinder(name="Ball_Collider", depth=2)
        bm = bmesh.new()
        bm.from_mesh(waist.data)
        sides = [edge for edge in bm.edges if abs(edge.verts[0].co.z - edge.verts[1].co.z) > 1]
        cut = bmesh.ops.subdivide_edges(bm, edges=sides, cuts=1)["geom_inner"]
        for vert in cut:
            if isinstance(vert, bmesh.types.BMVert):
                vert.co.x *= 0.6
                vert.co.y *= 0.6
        bm.to_mesh(waist.data)
        self.check("convex", '"Ball_Collider" has a dent', name="Ball_Collider")

    def test_a_dent(self):
        self.hull().data.vertices[0].co *= 0.5
        self.check("convex", '"Ball_Collider" has a dent', name="Ball_Collider")

    def test_a_flat_shape(self):
        for size in ((0, 0, 0), (1, 1, 0)):
            hull = self.hull()
            hull.scale = size
            bpy.context.view_layer.update()
            self.check("convex", '"Ball_Collider" is flat or has no size', name="Ball_Collider")
            bpy.data.objects.remove(hull)

    def test_too_many_triangles(self):
        self.hull(4)
        self.check("convex", '"Ball_Collider" has 1280 triangles, needs at most 255', name="Ball_Collider")

    def test_a_hole(self):
        scenes.delete_faces(self.hull(), lambda face: face.index == 0)
        self.check("convex", '"Ball_Collider": The surface has a hole', name="Ball_Collider")

    # wraps

    def wraps(self, detail="", **options):
        self.check("wraps", detail, name="Ball_Collider", target=NAMES[0], **options)

    def test_a_tight_shape(self):
        hull = self.hull()
        self.wraps()
        hull.location.y = 7
        self.wraps()
        hull.data.flip_normals()
        self.edit(hull)
        self.wraps()

    def test_a_box_is_too_large_for_a_ball(self):
        scenes.make_box(name="Ball_Collider", size=(2, 2, 2))
        self.wraps('"Ball_Collider" takes 1.9 times as much room as "Ball_LOD0" needs. It must be at most 1.6 times')
        self.wraps(larger=2)

    def test_a_shape_that_is_too_small(self):
        self.hull(radius=0.7)
        self.wraps('"Ball_LOD0" sticks out of "Ball_Collider" by 0.3')

    # fbx_levels

    def export(self, **options):
        folder = Path(tempfile.mkdtemp(prefix="blearn-"))
        self.addCleanup(shutil.rmtree, folder)
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / "work.blend"))
        bpy.ops.export_scene.fbx(filepath=str(folder / "ball.fbx"), **options)

    def in_file(self, detail=""):
        self.check("fbx_levels", detail, file="ball.fbx", names=NAMES)

    def test_a_file_that_is_up_to_date(self):
        for options in ({}, {"apply_scale_options": "FBX_SCALE_ALL", "bake_space_transform": True}):
            self.export(**options)
            self.in_file()

    def test_a_file_without_the_modifiers(self):
        self.export(use_mesh_modifiers=False)
        self.in_file('"Ball_LOD1" has 1280 triangles in "ball.fbx", and 640 now')

    def test_a_file_with_the_copies_side_by_side(self):
        self.half.location.y = 2.5
        for options in ({}, {"apply_scale_options": "FBX_SCALE_ALL", "bake_space_transform": True}):
            self.export(**options)
            self.in_file()
            self.half.location.y = 0
            self.in_file('"Ball_LOD1" is 2.5 m away from "Ball_LOD0" in "ball.fbx", and 0 m now')
            self.half.location.y = 2.5

    def test_a_file_without_a_level(self):
        self.far.name = "Other"
        self.export()
        self.far.name = NAMES[2]
        self.in_file('"Ball_LOD2" is not in "ball.fbx"')

    def test_no_file_leaves_the_advice_to_the_check_that_looks_for_it(self):
        [result] = checker.run_checks(bpy.context, {"checks": [{"rule": "fbx_levels", "label": "", "hint": "", "file": "ball.fbx", "names": NAMES}]})
        self.assertFalse(result["ok"])
