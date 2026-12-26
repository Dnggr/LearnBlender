"""Tests for the rules of level 5: a bump and a dent on a sculpt, symmetry and proportion."""

import math
import unittest

import bmesh
import bpy
from blearn import rules
from mathutils import Matrix

import scenes

CLAY = "Clay"


def clay(place=lambda x, y, z: (x, y, z)):
    """A ball of radius 1, with each point sent through `place`."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=1)
    for vert in bm.verts:
        vert.co = place(*vert.co)
    mesh = bpy.data.meshes.new(CLAY)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(CLAY, mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return obj


def hill(x, z, width=0.3):
    return math.exp(-(x * x + z * z) / (width * width))


def nose(by):
    return lambda x, y, z: (x, y - by * hill(x, z), z) if y < 0 else (x, y, z)


def tube(name="Tube", radius=0.5, sides=8, levels=3, high=1.0, cut=0):
    """An upright tube that is open at both ends. `cut` of its faces are cut into triangles."""
    points = [
        (radius * math.cos(math.tau * side / sides), radius * math.sin(math.tau * side / sides), high * level / (levels - 1))
        for level in range(levels)
        for side in range(sides)
    ]
    faces = []
    for level in range(levels - 1):
        for side in range(sides):
            a, b = level * sides + side, level * sides + (side + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    for face in faces[:cut]:
        faces.remove(face)
        faces += [face[:3], (face[0], face[2], face[3])]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return obj


def panel():
    """An upright board of 5 by 5 faces, 1 m high, that looks to the front."""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=5, y_subdivisions=5, size=1, location=(0, 0, 0.5), rotation=(math.pi / 2, 0, 0))
    obj = bpy.context.object
    obj.name = "Panel"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return obj


def inset(obj, test, times):
    """Inset the faces whose middle passes the test, all together."""
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    for face in obj.data.polygons:
        face.select = test(face.center)
    bpy.ops.object.mode_set(mode="EDIT")
    for _ in range(times):
        bpy.ops.mesh.inset(thickness=0.03)
    bpy.ops.object.mode_set(mode="OBJECT")


def trousers(gap=0.2, sides=(-1, 1)):
    """2 high: a box 1 wide on top of legs with a gap between them."""
    bm = bmesh.new()
    boxes = [((0, 0, 1.5), (1, 0.4, 1))] + [((side * (gap / 2 + 0.2), 0, 0.5), (0.4, 0.4, 1)) for side in sides]
    for middle, size in boxes:
        for vert in bmesh.ops.create_cube(bm, size=1)["verts"]:
            vert.co = [vert.co[axis] * size[axis] + middle[axis] for axis in range(3)]
    mesh = bpy.data.meshes.new(CLAY)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(CLAY, mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return obj


class SculptRules(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def relief(self, kind="bump", by=0.1, **more):
        return rules.relief(bpy.context, CLAY, kind, more.pop("across", [-0.05, 0.05]), more.pop("up", [0.4, 0.6]), by, **more)

    def test_a_plain_ball_has_no_nose_and_no_dent(self):
        clay()
        self.assertEqual(self.relief(), (False, "From the front, it sticks out by 2.5% of the height there, needs 10%"))
        self.assertEqual(self.relief("dent", 0.02), (False, "From the front, nothing is pressed in there, needs 2.0%"))

    def test_a_bump_counts_only_on_its_own_side(self):
        clay(nose(0.5))
        self.assertEqual(self.relief(), rules.OK)
        for look in ("back", "left", "right"):
            self.assertFalse(self.relief(look=look)[0], look)

    def test_a_dent_is_found_by_where_it_is(self):
        clay(lambda x, y, z: (x, y + 0.4 * hill(x - 0.4, z), z) if y < 0 else (x, y, z))
        self.assertEqual(self.relief("dent", 0.05, across=[0.1, 0.3]), rules.OK)
        self.assertFalse(self.relief("dent", 0.05, across=[-0.3, -0.1])[0])

    def test_the_other_sides_are_seen_as_blender_shows_them(self):
        # In the Right view +Y is on the right, in the Back view -X is.
        clay(lambda x, y, z: (x + 0.5 * hill(y - 0.4, z), y, z) if x > 0 else (x, y, z))
        self.assertEqual(self.relief(across=[0.15, 0.25], look="right"), rules.OK)
        self.assertFalse(self.relief(across=[-0.25, -0.15], look="right")[0])
        scenes.reset()
        clay(lambda x, y, z: (x, y + 0.5 * hill(x + 0.4, z), z) if y > 0 else (x, y, z))
        self.assertEqual(self.relief(across=[0.15, 0.25], look="back"), rules.OK)

    def test_size_and_place_of_the_object_make_no_difference(self):
        obj = clay(nose(0.5))
        obj.matrix_world = Matrix.Translation((5, -3, 2)) @ Matrix.Scale(3, 4)
        bpy.context.view_layer.update()
        self.assertEqual(self.relief(), rules.OK)

    def test_beside_the_model_there_is_no_surface(self):
        clay()
        self.assertEqual(self.relief(across=[2, 3]), (False, f'"{CLAY}" has no surface there'))

    def test_a_flat_mesh_is_refused_without_an_error(self):
        clay(lambda x, y, z: (x, y, 0))
        self.assertEqual(self.relief(), (False, f'"{CLAY}" is flat'))
        self.assertFalse(rules.proportion(bpy.context, CLAY, "x", "z", 1, 2)[0])

    def test_a_mesh_at_no_place_is_refused_without_an_error(self):
        obj = tube()
        for inside in (clay(), obj):
            inside.location.x = 1e20
            bpy.context.view_layer.update()
            for rule, options in ((rules.hugs, (0.02, 0.5)), (rules.faces_off, ())):
                self.assertEqual(rule(bpy.context, "Tube", CLAY, *options), (False, f'"{inside.name}" is much too far away to measure it. Press Alt + G in Object Mode'))
            inside.location.x = 0

    def test_symmetry_is_about_the_two_sides_of_x(self):
        clay(nose(0.5))
        self.assertEqual(rules.symmetric(bpy.context, CLAY), rules.OK)
        scenes.reset()
        clay(lambda x, y, z: (x + (0.5 * hill(y, z) if x > 0 else 0), y, z))
        ok, detail = rules.symmetric(bpy.context, CLAY)
        self.assertFalse(ok)
        self.assertRegex(detail, r"^\d+% of the points have no partner on the other side$")

    def test_symmetry_goes_with_the_object(self):
        obj = clay(nose(0.5))
        obj.location.x = 4
        bpy.context.view_layer.update()
        self.assertEqual(rules.symmetric(bpy.context, CLAY), rules.OK)

    def test_an_origin_beside_the_model_makes_no_difference(self):
        # Moved, and then the location was applied: the origin is far outside.
        clay(lambda x, y, z: (nose(0.5)(x, y, z)[0] + 3, nose(0.5)(x, y, z)[1] + 2, z))
        self.assertEqual(rules.symmetric(bpy.context, CLAY), rules.OK)
        self.assertEqual(self.relief(), rules.OK)
        scenes.reset()
        clay(lambda x, y, z: (x + 3 + (0.5 * hill(y, z) if x > 0 else 0), y, z))
        self.assertFalse(rules.symmetric(bpy.context, CLAY)[0])

    def test_proportion_counts_the_size_in_the_world(self):
        obj = clay()
        self.assertEqual(rules.proportion(bpy.context, CLAY, "x", "z", 1.2, 2), (False, "It is 1.00 times as wide as it is high, needs 1.2 to 2"))
        obj.scale.x = 1.5
        bpy.context.view_layer.update()
        self.assertEqual(rules.proportion(bpy.context, CLAY, "x", "z", 1.2, 2), rules.OK)

    def test_even_faces_wants_what_remesh_makes(self):
        obj = clay()
        # A UV Sphere has thin faces at its poles, and that is not one edge in ten that is too long.
        bpy.context.view_layer.objects.active = obj
        obj.data.remesh_voxel_size = 0.1
        bpy.ops.object.voxel_remesh()
        self.assertEqual(rules.even_faces(bpy.context, CLAY, 0.05), rules.OK)
        ok, detail = rules.even_faces(bpy.context, CLAY, 0.02)
        self.assertFalse(ok)
        self.assertRegex(detail, r"^An edge is \d\.\d% of the whole length, needs at most 2\.0%$")

    def test_even_faces_sees_a_part_that_was_pulled(self):
        clay(lambda x, y, z: (x * 4 if x > 0.3 else x, y, z))
        self.assertEqual(rules.even_faces(bpy.context, CLAY, 0.5), (False, "Some faces are much larger than the others"))

    def test_parts_at_counts_what_stands_side_by_side(self):
        trousers()
        self.assertEqual(rules.parts_at(bpy.context, CLAY, 0.25, 2), rules.OK)
        self.assertEqual(rules.parts_at(bpy.context, CLAY, 0.75, 1), rules.OK)
        self.assertEqual(rules.parts_at(bpy.context, CLAY, 0.25, 3), (False, "At 25% of its height it is 2 parts wide, seen from the front, needs 3 side by side"))
        self.assertEqual(rules.parts_at(bpy.context, CLAY, 0.75, 2), (False, "At 75% of its height it is 1 part wide, seen from the front, needs 2 side by side"))

    def test_parts_at_says_when_the_model_looks_to_the_side(self):
        obj = trousers()
        for turn in (60, 90, 240):
            obj.rotation_euler.z = math.radians(turn)
            bpy.context.view_layer.update()
            ok, detail = rules.parts_at(bpy.context, CLAY, 0.25, 2)
            self.assertFalse(ok)
            self.assertIn("does not look to the front", detail, turn)
            self.assertEqual(rules.parts_at(bpy.context, CLAY, 0.25, 3)[1][:6], "At 25%")

    def test_parts_at_measures_the_widest_part(self):
        trousers()
        self.assertEqual(rules.parts_at(bpy.context, CLAY, 0.75, 1, 0.45, 0.55), rules.OK)
        self.assertEqual(rules.parts_at(bpy.context, CLAY, 0.75, 1, 0.6), (False, "At 75% of its height the widest part is 50% of the height, needs at least 60%"))
        self.assertEqual(rules.parts_at(bpy.context, CLAY, 0.75, 1, 0, 0.4), (False, "At 75% of its height the widest part is 50% of the height, needs at most 40%"))

    def test_parts_at_sees_one_part_where_boxes_touch(self):
        trousers(gap=0.0)
        self.assertEqual(rules.parts_at(bpy.context, CLAY, 0.25, 1), rules.OK)

    def test_symmetry_and_parts_count_what_a_mirror_modifier_makes(self):
        obj = trousers(sides=(1,))
        self.assertFalse(rules.symmetric(bpy.context, CLAY)[0])
        obj.modifiers.new("Mirror", "MIRROR").use_bisect_axis[0] = True
        bpy.context.view_layer.update()
        self.assertEqual(rules.symmetric(bpy.context, CLAY), rules.OK)
        self.assertEqual(rules.parts_at(bpy.context, CLAY, 0.25, 2), rules.OK)

    def test_only_quads_counts_the_other_faces(self):
        tube()
        self.assertEqual(rules.only_quads(bpy.context, "Tube"), rules.OK)
        tube(name="Fan", cut=1)
        self.assertEqual(rules.only_quads(bpy.context, "Fan"), (False, "2 faces are triangles, needs only faces with 4 corners"))
        bpy.ops.mesh.primitive_circle_add(vertices=6, fill_type="NGON")
        self.assertEqual(rules.only_quads(bpy.context, "Circle"), (False, "1 face does not have 4 corners"))

    def test_faces_between_has_two_limits(self):
        tube()
        self.assertEqual(rules.faces_between(bpy.context, "Tube", 16, 16), rules.OK)
        self.assertEqual(rules.faces_between(bpy.context, "Tube", 17, 30), (False, "It has 16 faces, needs 17 to 30"))
        self.assertEqual(rules.faces_between(bpy.context, "Tube", 1, 15), (False, "It has 16 faces, needs 1 to 15"))

    def test_hugs_wants_the_points_near_and_the_sculpt_covered(self):
        tube(name=CLAY, sides=32, levels=9)
        tube(radius=0.51)
        self.assertEqual(rules.hugs(bpy.context, "Tube", CLAY, 0.03, 0.9), rules.OK)
        tube(name="Wide", radius=0.6)
        self.assertEqual(rules.hugs(bpy.context, "Wide", CLAY, 0.03, 0.9), (False, 'A point is 0.100 m away from the surface of "Clay", needs at most 0.03 m'))
        tube(name="Short", radius=0.51, high=0.5)
        self.assertEqual(rules.hugs(bpy.context, "Short", CLAY, 0.03, 0.9), (False, 'It covers 56% of "Clay", needs 90%'))
        self.assertEqual(rules.hugs(bpy.context, "Tube", "Gone", 0.03, 0.9)[0], False)

    def test_faces_off_takes_the_outside_from_the_sculpt(self):
        tube(name=CLAY, sides=32, levels=9)
        obj = tube(radius=0.51)
        self.assertEqual(rules.faces_off(bpy.context, "Tube", CLAY), rules.OK)
        obj.data.polygons[0].flip()
        self.assertEqual(rules.faces_off(bpy.context, "Tube", CLAY), (False, '1 face looks into "Clay", with the back to the outside'))
        obj.data.polygons[0].flip()
        obj.data.flip_normals()
        self.assertEqual(rules.faces_off(bpy.context, "Tube", CLAY), (False, 'All faces look into "Clay", so the mesh is inside out'))
        # Blender shows a mesh with a negative scale with the same side outside, so it stays inside out.
        obj.scale.x = -1
        bpy.context.view_layer.update()
        self.assertFalse(rules.faces_off(bpy.context, "Tube", CLAY)[0])

    def test_faces_off_a_sculpt_that_was_mirrored_by_its_scale(self):
        tube(), tube("Clay", radius=0.48, sides=32)
        self.assertEqual(rules.faces_off(bpy.context, "Tube", "Clay"), rules.OK)
        for name in ("Clay", "Tube"):
            bpy.data.objects[name].scale.x = -1
            bpy.context.view_layer.update()
            self.assertEqual(rules.faces_off(bpy.context, "Tube", "Clay"), rules.OK, name)

    def test_a_hidden_object_is_not_judged_without_its_modifiers(self):
        obj = clay(lambda x, y, z: (abs(x), y, z))
        mirror = obj.modifiers.new("Mirror", "MIRROR")
        self.assertTrue(mirror.show_viewport)
        aside = bpy.data.collections.new("Aside")
        bpy.context.scene.collection.children.link(aside)
        bpy.context.view_layer.update()
        self.assertEqual(rules.symmetric(bpy.context, CLAY), rules.OK)
        obj.hide_set(True)
        self.assertEqual(rules.symmetric(bpy.context, CLAY), rules.OK)
        self.assertRegex(rules.object_exists(bpy.context, CLAY, shown=True)[1], "press Alt \\+ H")
        obj.hide_set(False)
        obj.hide_viewport = True
        bpy.context.view_layer.update()
        why = '"Clay" is hidden: the screen on its line, Disable in Viewports, is off'
        self.assertEqual(rules.object_exists(bpy.context, CLAY, shown=True), (False, why))
        for rule in (lambda *options: rules.symmetric(*options), lambda *options: rules.no_holes(*options, modifiers=True)):
            self.assertEqual(rule(bpy.context, CLAY), (False, f"{why}. So its modifiers do nothing now"))
        obj.hide_viewport = False
        bpy.context.scene.collection.objects.unlink(obj)
        aside.objects.link(obj)
        bpy.context.view_layer.layer_collection.children["Aside"].exclude = True
        bpy.context.view_layer.update()
        ok, detail = rules.object_exists(bpy.context, CLAY, shown=True)
        self.assertFalse(ok)
        self.assertIn('"Aside"', detail)
        self.assertEqual(rules.symmetric(bpy.context, CLAY), (False, f"{detail}. So its modifiers do nothing now"))
        # Without modifiers there is nothing that is missing.
        obj.modifiers.clear()
        self.assertNotIn("hidden", rules.symmetric(bpy.context, CLAY)[1])

    def test_rings_between_counts_rings(self):
        tube(levels=5)
        self.assertEqual(rules.rings_between(bpy.context, "Tube", 0.2, 0.8, 3), rules.OK)
        self.assertEqual(rules.rings_between(bpy.context, "Tube", 0.4, 0.6, 2), (False, "There is 1 ring between 40% and 60% of its height, needs 2"))
        tube(name="Ten", sides=10, levels=5)
        self.assertEqual(rules.rings_between(bpy.context, "Ten", 0.2, 0.8, 3), rules.OK)
        tube(name="Cut", levels=5, cut=32)
        self.assertEqual(rules.rings_between(bpy.context, "Cut", 0.2, 0.8, 3), rules.OK)

    def test_rings_round_counts_insets(self):
        obj = panel()
        ask = lambda count=2: rules.rings_round(bpy.context, "Panel", [-0.1, 0.1], [0.4, 0.6], count)
        self.assertEqual(ask(), (False, "There are 0 closed rings of faces there, needs 2"))
        inset(obj, lambda at: abs(at.x) < 0.1 and abs(at.z - 0.5) < 0.1, 1)
        self.assertEqual(ask(), (False, "There is 1 closed ring of faces there, needs 2"))
        inset(obj, lambda at: abs(at.x) < 0.1 and abs(at.z - 0.5) < 0.09, 1)
        self.assertEqual(ask(), rules.OK)

    def test_rings_round_a_row_of_faces(self):
        obj = panel()
        inset(obj, lambda at: abs(at.x) < 0.3 and abs(at.z - 0.5) < 0.1, 2)
        self.assertEqual(rules.rings_round(bpy.context, "Panel", [-0.02, 0.02], [0.45, 0.55], 2), rules.OK)
        self.assertFalse(rules.rings_round(bpy.context, "Panel", [-0.02, 0.02], [0.8, 0.9], 1)[0])

    def test_rings_round_with_the_origin_beside_the_model(self):
        obj = panel()
        inset(obj, lambda at: abs(at.x) < 0.1 and abs(at.z - 0.5) < 0.1, 1)
        obj.data.transform(Matrix.Translation((3, 0, 0)))
        self.assertEqual(rules.rings_round(bpy.context, "Panel", [-0.1, 0.1], [0.4, 0.6], 1), rules.OK)

    def test_rings_round_needs_four_corners(self):
        obj = panel()
        inset(obj, lambda at: abs(at.x) < 0.1 and abs(at.z - 0.5) < 0.1, 2)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.quads_convert_to_tris()
        self.assertFalse(rules.rings_round(bpy.context, "Panel", [-0.1, 0.1], [0.4, 0.6], 1)[0])
        bpy.ops.object.mode_set(mode="OBJECT")

    def test_triangles_at_most_counts_with_modifiers(self):
        obj = tube()
        self.assertEqual(rules.triangles_at_most(bpy.context, "Tube", 32), rules.OK)
        self.assertEqual(rules.triangles_at_most(bpy.context, "Tube", 31), (False, "It has 32 triangles, needs at most 31"))
        obj.modifiers.new("Array", "ARRAY").count = 2
        bpy.context.view_layer.update()
        self.assertEqual(rules.triangles_at_most(bpy.context, "Tube", 63), (False, "It has 64 triangles, needs at most 63"))

    def test_all_of_them_work_in_sculpt_mode_and_edit_mode(self):
        obj = clay(nose(0.5))
        bpy.context.view_layer.objects.active = obj
        for mode in ("SCULPT", "EDIT"):
            bpy.ops.object.mode_set(mode=mode)
            self.assertEqual(self.relief(), rules.OK, mode)
            self.assertEqual(rules.symmetric(bpy.context, CLAY), rules.OK, mode)
            self.assertTrue(rules.proportion(bpy.context, CLAY, "x", "z", 0.9, 1.1)[0], mode)
        bpy.ops.object.mode_set(mode="OBJECT")


if __name__ == "__main__":
    unittest.main()
