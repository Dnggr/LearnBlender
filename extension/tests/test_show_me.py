"""Show me: what the button selects for each rule that knows where its problem is, and what it does in odd scenes."""

import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import bmesh
import bpy
from mathutils import Matrix, Vector

import blearn
import scenes
from blearn import checker, lessons, places, show_me
from test_animation_rules import key
from test_fairness import LESSONS, THINGS, fill, fitting, wanted
from test_rig_rules import block, rig
from test_uv_rules import good_seams, make_barrel, move_uvs, unwrap, mark
from test_view_rules import in_viewport, view

NAME = "Thing"
CRATE = {"rule": "scale_applied", "name": NAME}
NGONS = {"rule": "no_ngons", "name": NAME}


def near(*wanted):
    """A test for a place: whether its middle is there. None stands for any number."""
    return lambda at: all(want is None or abs(want - have) < 1e-3 for want, have in zip(wanted, at))


def middles(bm, kind):
    """The middle of each part of one kind, and whether it is selected."""
    parts = {"VERT": bm.verts, "EDGE": bm.edges, "FACE": bm.faces}[kind]
    corners = [[part.co] if kind == "VERT" else [vert.co for vert in part.verts] for part in parts]
    return [(tuple(sum(axis) / len(at) for axis in zip(*at)), part.select) for at, part in zip(corners, parts)]


def edit(obj, change):
    """Change a mesh in Object Mode through a function that gets it as a BMesh."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    change(bm)
    bm.to_mesh(obj.data)
    bm.free()


def add_face(*corners):
    return lambda bm: bm.faces.new([bm.verts.new(corner) for corner in corners])


class ShowMeCase(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        blearn.register()
        self.addCleanup(blearn.unregister)
        self.message = None

    def press(self, check, result="FINISHED"):
        """Press the button of this check. Nothing but the mode, the selection and the active object may change."""
        bpy.context.view_layer.update()
        meshes = {mesh.name: [tuple(vert.co) for vert in mesh.vertices] for mesh in bpy.data.meshes if not mesh.is_editmode}
        places = {obj.name: (tuple(map(tuple, obj.matrix_world)), obj.hide_get()) for obj in bpy.context.view_layer.objects}
        real = show_me.show

        def listen(*args):
            told = real(*args)
            self.message = told[1]
            return told

        with mock.patch.object(lessons, "get_lesson", return_value={"checks": [check]}), mock.patch.object(show_me, "show", listen):
            # True makes an undo step, as a press on the button does.
            self.assertEqual(bpy.ops.blearn.show_me("EXEC_DEFAULT", True, number=0), {result})
        for mesh, corners in meshes.items():
            self.assertEqual([tuple(vert.co) for vert in bpy.data.meshes[mesh].vertices], corners)
        self.assertEqual({obj.name: (tuple(map(tuple, obj.matrix_world)), obj.hide_get()) for obj in bpy.context.view_layer.objects}, places)

    def assert_objects(self, *names):
        """Exactly these are selected in Object Mode, and the first one is active."""
        self.assertEqual(bpy.context.mode, "OBJECT")
        self.assertEqual({obj.name for obj in bpy.context.view_layer.objects if obj.select_get()}, set(names))
        self.assertEqual(bpy.context.view_layer.objects.active.name, names[0])

    def assert_parts(self, kind, wanted, count=None, name=NAME):
        """In Edit Mode of the object, exactly the parts whose middle is `wanted` are selected, and there are `count`."""
        obj = bpy.context.scene.objects[name]
        self.assertEqual(bpy.context.mode, "EDIT_MESH")
        self.assertEqual(bpy.context.view_layer.objects.active, obj)
        self.assertEqual(bpy.context.selected_objects, [obj])
        self.assertEqual(list(bpy.context.tool_settings.mesh_select_mode), [kind == mode for mode in ("VERT", "EDGE", "FACE")])
        found = middles(bmesh.from_edit_mesh(obj.data), kind)
        self.assertTrue(any(selected for _at, selected in found), "nothing is selected")
        self.assertEqual([at for at, selected in found if selected], [at for at, _selected in found if wanted(at)])
        if count is not None:
            self.assertEqual(sum(selected for _at, selected in found), count)

    def assert_bones(self, *names, rig="Rig"):
        obj = bpy.context.scene.objects[rig]
        self.assertEqual(bpy.context.mode, "POSE")
        self.assertEqual(bpy.context.view_layer.objects.active, obj)
        self.assertEqual({bone.name for bone in obj.pose.bones if bone.select}, set(names))
        self.assertEqual(obj.data.bones.active.name, names[0])


class MeshPlaceTests(ShowMeCase):
    """For each rule about single parts of a mesh, a bad mesh and the parts that must be selected."""

    def test_ngons(self):
        scenes.make_cylinder()
        self.press(NGONS)
        self.assert_parts("FACE", lambda at: abs(at[2]) > 0.4, 2)
        self.assertEqual(self.message, '2 faces of "Thing" are selected in Edit Mode')

    def test_triangles(self):
        obj = scenes.make_box()
        edit(obj, add_face((2, 0, 0), (3, 0, 0), (2.5, 1, 0)))
        self.press({"rule": "only_quads", "name": NAME})
        self.assert_parts("FACE", lambda at: at[0] > 1, 1)
        self.assertEqual(self.message, '1 face of "Thing" is selected in Edit Mode')

    def test_doubled_points(self):
        obj = scenes.make_box()
        edit(obj, lambda bm: bm.verts.new((0.5, 0.5, 0.5)))
        self.press({"rule": "no_doubled_vertices", "name": NAME})
        self.assert_parts("VERT", near(0.5, 0.5, 0.5), 2)

    def test_a_hole(self):
        obj = scenes.make_box()
        scenes.delete_faces(obj, lambda face: face.normal.z > 0.5)
        self.press({"rule": "no_holes", "name": NAME})
        self.assert_parts("EDGE", near(None, None, 0.5), 4)

    def test_a_face_inside(self):
        obj = scenes.make_box((1, 1, 2))
        scenes.cut(obj, (0, 0, 0), (0, 0, 1))
        edit(obj, lambda bm: bmesh.ops.contextual_create(bm, geom=[edge for edge in bm.edges if all(abs(v.co.z) < 1e-6 for v in edge.verts)]))
        self.press({"rule": "no_holes", "name": NAME})
        self.assert_parts("EDGE", near(None, None, 0), 4)

    def test_a_part_inside(self):
        obj = scenes.make_box((2, 2, 2))
        edit(obj, lambda bm: bmesh.ops.create_cube(bm, size=1))
        self.press({"rule": "no_holes", "name": NAME})
        self.assert_parts("FACE", lambda at: max(map(abs, at)) < 0.6, 6)

    def test_faces_inward(self):
        obj = scenes.make_box()
        edit(obj, lambda bm: [face.normal_flip() for face in bm.faces if face.normal.x > 0.5])
        self.press({"rule": "faces_outward", "name": NAME})
        self.assert_parts("FACE", near(0.5, 0, 0), 1)

    def test_all_faces_inward(self):
        obj = scenes.make_box()
        edit(obj, lambda bm: bmesh.ops.reverse_faces(bm, faces=bm.faces))
        self.press({"rule": "faces_outward", "name": NAME})
        self.assert_parts("FACE", lambda at: True, 6)

    def test_loose_edges(self):
        obj = scenes.make_box()
        edit(obj, lambda bm: bm.edges.new((bm.verts.new((2, 0, 0)), bm.verts.new((3, 0, 0)))))
        self.press({"rule": "no_loose_parts", "name": NAME})
        self.assert_parts("EDGE", near(2.5, 0, 0), 1)

    def test_loose_points_and_edges(self):
        obj = scenes.make_box()
        edit(obj, lambda bm: (bm.edges.new((bm.verts.new((2, 0, 0)), bm.verts.new((3, 0, 0)))), bm.verts.new((4, 0, 0))))
        self.press({"rule": "no_loose_parts", "name": NAME})
        self.assert_parts("VERT", lambda at: at[0] > 1, 3)

    def test_faces_that_pass_through_each_other(self):
        obj = scenes.make_box()
        edit(obj, add_face((-0.2, -0.2, 0.3), (0.2, -0.2, 0.3), (0, 0, 0.8)))
        self.press({"rule": "no_intersecting_faces", "name": NAME})
        self.assert_parts("FACE", lambda at: near(0, 0, 0.5)(at) or abs(at[2] - 1.4 / 3) < 1e-3, 2)

    def test_crossed_faces(self):
        obj = scenes.make_box()
        edit(obj, add_face((2, 0, 0), (3, 1, 0), (3, 0, 0), (2, 1, 0)))
        self.press({"rule": "no_crossed_faces", "name": NAME})
        self.assert_parts("FACE", lambda at: at[0] > 1, 1)

    def test_sharp_edges(self):
        scenes.make_block("top", name=NAME)
        self.press({"rule": "no_sharp_edges", "name": NAME})
        # The four edges round the floor and the four upright ones below the bevel.
        self.assert_parts("EDGE", lambda at: at[2] < 0.2, 8)

    def test_edges_whose_bevel_is_hard_to_see(self):
        obj = scenes.make_block("all", 0.002, name=NAME)
        scenes.cut(obj, (0, 0, 0), (1, 0, 0))
        self.press({"rule": "no_sharp_edges", "name": NAME, "min_width": 0.02})
        # Every strip with its outline, and not the line in the middle of the four sides.
        self.assert_parts("EDGE", lambda at: abs(at[0]) > 1e-3 or min(abs(at[1]), abs(at[2] - 0.2)) > 1e-3)

    def test_the_same_with_a_missing_face(self):
        obj = scenes.make_block("all", name=NAME)
        scenes.delete_faces(obj, lambda face: face.normal.z > 0.9)
        self.press({"rule": "no_sharp_edges", "name": NAME, "closed": True})
        self.assert_parts("EDGE", near(None, None, 0.4), 4)

    def test_what_a_mirror_needs(self):
        half = scenes.make_half(name=NAME)
        edit(half, lambda bm: setattr(min(bm.verts, key=lambda vert: vert.co.x + vert.co.z + vert.co.y).co, "x", -0.1))
        self.press({"rule": "mirror_one_side", "name": NAME})
        self.assert_parts("VERT", near(-0.1), 1)
        self.press({"rule": "mirror_joined", "name": NAME})
        self.assert_parts("VERT", near(-0.1), 1)

    def test_a_gap_in_the_middle(self):
        scenes.make_half(name=NAME, start=0.1)
        self.press({"rule": "mirror_joined", "name": NAME})
        self.assert_parts("VERT", near(0.1), 4)

    def test_a_face_in_the_middle_of_a_mirror(self):
        scenes.make_half(raised=(0,), name=NAME, clip=False)
        self.press({"rule": "mirror_no_inner_faces", "name": NAME})
        self.assert_parts("FACE", near(0), 1)

    def test_where_it_rests_and_what_covers_it(self):
        scenes.make_bench(legs=3, name=NAME)
        self.press({"rule": "ground_contacts", "name": NAME, "count": 4})
        self.assert_parts("VERT", near(None, None, 0), 12)
        self.press({"rule": "top_coverage", "name": NAME, "at_most": 0.01})
        self.assert_parts("FACE", near(None, None, 1.4), 3)

    def test_separate_pieces(self):
        obj = scenes.make_box()
        edit(obj, lambda bm: bmesh.ops.create_cube(bm, size=0.5, matrix=Matrix.Translation((2, 0, 0))))
        self.press({"rule": "one_piece", "name": NAME})
        self.assert_parts("FACE", lambda at: at[0] > 1, 6)

    def test_the_place_of_a_cut(self):
        obj = scenes.make_box((1, 1, 2))
        for height in (-0.5, 0, 0.5):
            scenes.cut(obj, (0, 0, height), (0, 0, 1))
        self.press({"rule": "parts_at", "name": NAME, "up": 0.6, "count": 2})
        self.assert_parts("FACE", near(None, None, 0.25), 4)
        self.press({"rule": "rings_between", "name": NAME, "low": 0.55, "high": 0.7, "count": 1})
        self.assert_parts("FACE", near(None, None, 0.25), 4)

    def test_the_part_that_should_stick_out(self):
        obj = scenes.make_box((1, 1, 1))
        for place in (-0.25, 0, 0.25):
            scenes.cut(obj, (0, 0, place), (0, 0, 1))
            scenes.cut(obj, (place, 0, 0), (1, 0, 0))
        self.press({"rule": "relief", "name": NAME, "kind": "bump", "across": [0.01, 0.2], "up": [0.51, 0.7], "by": 0.1})
        self.assert_parts("FACE", near(0.125, -0.5, 0.125), 1)

    def test_no_partner_on_the_other_side(self):
        obj = scenes.make_box()
        edit(obj, lambda bm: setattr(max(bm.verts, key=lambda vert: sum(vert.co)).co, "z", 0.9))
        self.press({"rule": "symmetric", "name": NAME, "share": 1})
        self.assertEqual(bpy.context.mode, "EDIT_MESH")
        self.assertTrue(all(at[2] > 0 for at, selected in middles(bmesh.from_edit_mesh(obj.data), "VERT") if selected))

    def test_a_light_mesh_on_a_sculpt(self):
        scenes.make_box((2, 2, 2), name="Clay")
        obj = scenes.make_box((2.02, 2.02, 2.02))
        edit(obj, lambda bm: (bm.verts.ensure_lookup_table(), bm.faces.ensure_lookup_table(), bm.faces[0].normal_flip()))
        first = middles(self.read(obj), "FACE")[0][0]
        self.press({"rule": "faces_off", "name": NAME, "target": "Clay"})
        self.assert_parts("FACE", near(*first), 1)
        bpy.ops.object.mode_set(mode="OBJECT")
        edit(obj, add_face((0, 0, 1.5), (0.1, 0, 1.5), (0, 0.1, 1.5)))
        self.press({"rule": "hugs", "name": NAME, "target": "Clay", "within": 0.1, "covers": 0.1})
        self.assert_parts("VERT", near(None, None, 1.5), 3)

    def read(self, obj):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        self.addCleanup(bm.free)
        return bm

    def test_faces_with_another_material(self):
        obj = scenes.make_box()
        obj.data.materials.append(bpy.data.materials.new("Wood"))
        obj.data.materials.append(None)
        for face in obj.data.polygons:
            face.material_index = int(face.normal.y > 0.5)
        self.press({"rule": "material_on_faces", "name": NAME})
        self.assert_parts("FACE", near(0, 0.5, 0), 1)

    def test_a_part_with_the_wrong_material(self):
        obj = scenes.make_box()
        edit(obj, lambda bm: bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((0, 0, 3))))
        red = bpy.data.materials.new("Red")
        red.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1, 0, 0, 1)
        obj.data.materials.append(red)
        self.press({"rule": "material_look", "name": NAME, "part": "head", "at": [0.5, 0.5, 0.875], "look": "iron"})
        self.assert_parts("FACE", lambda at: at[2] > 2, 6)

    def test_faces_of_another_size(self):
        obj = scenes.make_box()
        for step in range(5):
            edit(obj, lambda bm: bmesh.ops.create_cube(bm, size=0.2, matrix=Matrix.Translation((2 + step, 0, 0))))
        self.press({"rule": "even_faces", "name": NAME, "size": 1})
        self.assert_parts("EDGE", lambda at: at[0] < 1, 12)

    def test_the_faces_that_should_lie_in_rings(self):
        scenes.make_box()
        self.press({"rule": "rings_round", "name": NAME, "across": [-0.1, 0.1], "up": [0.4, 0.6], "count": 9})
        # The one in front and the four beside it.
        self.assert_parts("FACE", lambda at: at[1] < 0.4, 5)

    def test_a_cut_in_the_uv_map_without_a_seam(self):
        obj = make_barrel()
        mark(obj, good_seams)
        unwrap(obj)
        side = next(face.index for face in obj.data.polygons if len(face.vertices) == 4)
        move_uvs(obj, lambda uv: uv * 0.5, [side])
        self.press({"rule": "uv_seams", "name": "Barrel", "at_most": 6})
        bm = bmesh.from_edit_mesh(obj.data)
        chosen = {edge for edge in bm.edges if edge.select}
        self.assertTrue(chosen)
        self.assertTrue(all(any(face.index == side for face in edge.link_faces) and not edge.seam for edge in chosen))

    def test_uv_maps(self):
        obj = make_barrel()
        mark(obj, good_seams)
        unwrap(obj)
        ends = [face.index for face in obj.data.polygons if len(face.vertices) == 12]
        sides = {face.index for face in obj.data.polygons} - set(ends)
        self.assertEqual(len(ends), 2)
        barrel = {"name": "Barrel"}

        def selected():
            self.assertEqual(bpy.context.mode, "EDIT_MESH")
            found = [face.index for face in bmesh.from_edit_mesh(obj.data).faces if face.select]
            bpy.ops.object.mode_set(mode="OBJECT")
            return found

        move_uvs(obj, lambda uv: uv * 0.4)
        move_uvs(obj, lambda uv: uv + type(uv)((2, 0)), [ends[1]])
        self.press({"rule": "uv_inside", **barrel})
        self.assertEqual(selected(), [ends[1]])
        move_uvs(obj, lambda uv: type(uv)((0, 0)), [ends[1]])
        self.press({"rule": "uv_area", **barrel})
        self.assertEqual(selected(), [ends[1]])
        move_uvs(obj, lambda uv: type(uv)((uv.x * 4, uv.y)), [ends[0]])
        self.press({"rule": "uv_stretch", **barrel})
        self.assertEqual(selected(), [ends[0]])
        # All faces on one place, as Reset leaves them.
        layer = obj.data.uv_layers.active.data
        for face in obj.data.polygons:
            for number, loop in enumerate(face.loop_indices):
                turn = math.tau * number / len(face.loop_indices)
                layer[loop].uv = (0.5 + 0.4 * math.cos(turn), 0.5 + 0.4 * math.sin(turn))
        self.press({"rule": "uv_no_overlap", **barrel})
        self.assertEqual(len(selected()), len(sides) + 2)
        self.press({"rule": "uv_whole_picture", **barrel})
        self.assertEqual(len(selected()), len(sides) + 2)

    def test_only_the_two_that_overlap_in_the_uv_map(self):
        obj = scenes.make_box()
        layer = obj.data.uv_layers.new().data
        for face in obj.data.polygons:
            for loop, (x, y) in zip(face.loop_indices, ((0, 0), (0.1, 0), (0.1, 0.1), (0, 0.1))):
                layer[loop].uv = (0.15 * min(face.index, 4) + x + (0.02 if face.index == 5 else 0), y)
        self.press({"rule": "uv_no_overlap", "name": NAME})
        self.assertEqual([face.index for face in bmesh.from_edit_mesh(obj.data).faces if face.select], [4, 5])

    def test_weights(self):
        rig({f"Extra {number}": ((number, 1, 0), (number, 1, 1), None) for number in range(5)})
        body = block()
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        body.modifiers.new("Armature", "ARMATURE").object = bpy.data.objects["Rig"]
        body.vertex_groups.new(name="Hips").add([0, 1, 2, 3, 4, 5, 6], 1, "REPLACE")
        spot = {"rig": "Rig", "name": "Body"}

        def corner(number):
            return near(*body.data.vertices[number].co)

        self.press({"rule": "follows_rig", **spot})
        self.assert_parts("VERT", corner(7), 1, "Body")
        self.press({"rule": "weights_add_up", **spot})
        self.assert_parts("VERT", corner(7), 1, "Body")
        self.press({"rule": "region_follows", **spot, "bone": "Hips", "low": [-1, -1, -1], "high": [1, 1, 2]})
        self.assert_parts("VERT", corner(7), 1, "Body")
        bpy.ops.object.mode_set(mode="OBJECT")
        for number in range(5):
            body.vertex_groups.new(name=f"Extra {number}").add([3], 0.1, "REPLACE")
        self.press({"rule": "bones_per_point", **spot})
        self.assert_parts("VERT", corner(3), 1, "Body")
        # Also when the pose moves the points and the learner is in the middle of something else.
        bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
        self.press({"rule": "bones_per_point", **spot})
        self.assert_parts("VERT", corner(3), 1, "Body")


class ModifierTests(ShowMeCase):
    """What the modifiers make can't be selected, so the part of the mesh that it was made from is."""

    def test_the_half_that_is_in_the_mesh(self):
        half = scenes.make_half(name=NAME)
        scenes.delete_faces(half, lambda face: face.calc_center_median().x > 0.59)
        self.press({"rule": "no_holes", "name": NAME, "modifiers": True})
        self.assert_parts("EDGE", near(0.6), 4)

    def test_a_modifier_that_only_moves_points(self):
        obj = scenes.make_cylinder()
        obj.modifiers.new("Move", "DISPLACE")
        self.press({**NGONS, "modifiers": True})
        self.assert_parts("FACE", lambda at: abs(at[2]) > 0.4, 2)

    def test_no_button_for_what_only_a_modifier_made(self):
        obj = scenes.make_box()
        bevel = obj.modifiers.new("Bevel", "BEVEL")
        bevel.segments, bevel.affect = 2, "VERTICES"
        check = {**NGONS, "modifiers": True}
        ok, detail, place = checker.check_now(bpy.context, check)
        self.assertEqual((ok, place), (False, None), detail)
        self.press(check, "CANCELLED")
        self.assertIn("can't be shown", self.message)


class ObjectPlaceTests(ShowMeCase):
    def test_one_object_of_several(self):
        for number, name in enumerate(("Barrel", NAME, "Crate")):
            scenes.make_box(name=name, location=(3 * number, 0, 0))
        bpy.data.objects[NAME].scale = (2, 1, 1)
        bpy.data.objects["Barrel"].select_set(True)
        self.press(CRATE)
        self.assert_objects(NAME)
        self.assertEqual(self.message, '"Thing" is selected in Object Mode')
        self.press({"rule": "stands_on", "name": "Crate", "other": "Barrel"})
        self.assert_objects("Crate")
        self.press({"rule": "nothing_else", "names": ["Crate", NAME]})
        self.assert_objects("Barrel")
        self.press({"rule": "nothing_else", "names": ["Crate"]})
        self.assert_objects("Barrel", NAME)
        self.assertEqual(self.message, '"Barrel" and "Thing" are selected in Object Mode')

    def test_a_list_of_objects(self):
        for number in range(4):
            scenes.make_box(name=f"Crate {number}", location=(3 * number, 0, 0)).scale.x = 1 + number % 2
        names = [f"Crate {number}" for number in range(4)]
        self.press({"rule": "each", "names": names, "check": "scale_applied"})
        self.assert_objects("Crate 1", "Crate 3")
        edit(bpy.data.objects["Crate 2"], add_face((2, 0, 0), (3, 0, 0), (3, 1, 0), (2, 1, 0), (1, 0.5, 0)))
        self.press({"rule": "each", "names": names, "check": "no_ngons"})
        self.assert_parts("FACE", lambda at: at[0] > 1, 1, "Crate 2")

    def test_overlapping_and_linked(self):
        one = scenes.make_box()
        other = scenes.make_box((2, 1, 1), name="Crate", location=(0.5, 0, 0))
        self.press({"rule": "stands_free", "name": NAME})
        self.assert_objects(NAME, "Crate")
        other.data = one.data
        self.press({"rule": "own_meshes", "names": [NAME, "Crate"]})
        self.assert_objects("Crate")
        self.press({"rule": "alike_objects", "name": NAME, "count": 2})
        self.assert_objects("Crate")

    def test_moved_objects_and_children(self):
        scenes.make_box()
        child = scenes.make_box(name="Crate", location=(5, 0, 0))
        child.parent = bpy.data.objects[NAME]
        self.press({"rule": "objects_in_place", "places": {NAME: [[-0.5] * 3, [0.5] * 3], "Crate": [[0, 0, 0], [1, 1, 1]]}})
        self.assert_objects("Crate")
        self.press({"rule": "no_parents", "names": [NAME, "Crate"]})
        self.assert_objects("Crate")

    def test_a_collection(self):
        scenes.make_box()
        scenes.make_box(name="Crate")
        home = bpy.data.collections.new("Crates")
        bpy.context.scene.collection.children.link(home)
        home.objects.link(bpy.data.objects[NAME])
        self.press({"rule": "collection_holds", "collection": "Crates", "names": ["Crate"]})
        self.assert_objects("Crate", NAME)

    def test_a_name_that_is_nearly_right(self):
        scenes.make_box(name="crate")
        self.press({"rule": "object_exists", "name": "Crate"})
        self.assert_objects("crate")
        self.press({"rule": "objects_named", "wanted": ["Barrel", "Crate"]}, "CANCELLED")

    def test_lights_and_the_camera(self):
        scenes.make_box()
        for name in ("Key", "Fill", "Lamp"):
            scenes.add_object(name, bpy.data.lights.new(name, "SPOT")).location = (5, 0, 5)
        eye = scenes.add_object("Eye", bpy.data.cameras.new("Eye"))
        bpy.context.scene.camera = eye
        bpy.context.view_layer.update()
        self.press({"rule": "light_aimed", "light": "Key", "on": NAME})
        self.assert_objects("Key")
        self.press({"rule": "light_exists", "light": "Fill", "kinds": ["AREA"]})
        self.assert_objects("Fill")
        self.press({"rule": "only_lights", "lights": ["Key", "Fill"]})
        self.assert_objects("Lamp")
        self.press({"rule": "camera_frames", "name": NAME, "fills": [0.5, 0.9]})
        self.assert_objects("Eye")
        self.press({"rule": "camera_active", "camera": "Lamp"})
        self.assert_objects("Lamp")
        eye.location, eye.rotation_euler = (0, -9, 0), (math.radians(90), 0, 0)
        scenes.make_box((3, 0.1, 3), name="Wall", location=(0, -3, 0))
        self.press({"rule": "camera_clear", "name": NAME})
        self.assert_objects("Wall")


class BonePlaceTests(ShowMeCase):
    def test_bones(self):
        obj = rig({"Leg.L": ((0.2, 0, 0.9), (0.2, 0, 0.1), None)})
        self.press({"rule": "bone_parents", "rig": "Rig", "parents": {"Leg.L": "Hips", "Leg.R": "Hips"}})
        self.assert_bones("Leg.L")
        self.assertEqual(self.message, '"Leg.L" is selected in Pose Mode')
        self.press({"rule": "free_controls", "rig": "Rig", "bones": ["Hips"]})
        self.assert_bones("Hips")
        self.press({"rule": "joints_at", "rig": "Rig", "places": {"Leg.R": [0, 0, 0], "Leg.L": [0.2, 0, 0.9]}})
        self.assert_bones("Leg.R")
        self.press({"rule": "bone_copies", "rig": "Rig", "bone": "Hips", "source": "Leg.L"})
        self.assert_bones("Hips")
        self.press({"rule": "bones_posed", "rig": "Rig", "count": 1, "bones": ["Leg.L", "Leg.R"]})
        self.assert_bones("Leg.L", "Leg.R")
        self.press({"rule": "bones_exist", "rig": "Rig", "bones": ["hips"]})
        self.assert_bones("Hips")
        self.press({"rule": "bone_copies", "rig": "Rig", "bone": "Hips", "source": "Tail"}, "CANCELLED")
        self.press({"rule": "bones_front_back", "rig": "Rig", "bones": ["Leg.R", "Leg.L"], "least": 1})
        self.assert_bones("Leg.R", "Leg.L")
        self.assertEqual(obj.data.pose_position, "POSE")

    def test_bones_and_the_body(self):
        rig({"Leg.R": ((-0.2, 0, 0.9), (-0.2, 0, -2), "Hips")})
        block(name="Body")
        self.press({"rule": "bones_inside", "rig": "Rig", "name": "Body"})
        self.assert_bones("Leg.R")
        self.press({"rule": "bones_mirrored", "rig": "Rig"})
        self.assert_bones("Leg.L", "Leg.R")
        self.press({"rule": "bone_ends", "rig": "Rig", "name": "Body", "ends": {"Hips": [0, 0.1]}})
        self.assert_bones("Hips")
        self.press({"rule": "hangs_on_bone", "rig": "Rig", "name": "Body", "bone": "Hips"})
        self.assert_objects("Body")

    def test_keyframes(self):
        crate = scenes.make_box()
        scenes.make_box(name="Other")
        key(crate, 1, location=(0, 0, 0))
        key(crate, 20, location=(1, 0, 0))
        self.press({"rule": "loops", "object": NAME})
        self.assert_objects(NAME)
        obj = rig()
        obj.pose.bones["Hips"].keyframe_insert("location", frame=1)
        obj.pose.bones["Leg.L"].keyframe_insert("location", frame=1)
        obj.pose.bones["Leg.L"].location.y = 1
        obj.pose.bones["Leg.L"].keyframe_insert("location", frame=20)
        self.press({"rule": "loops", "object": "Rig"})
        self.assert_bones("Leg.L")
        self.press({"rule": "keys_at", "object": "Rig", "frames": [20], "bones": ["Hips", "Leg.L"]})
        self.assert_bones("Hips")
        self.press({"rule": "holds_still", "object": "Rig", "bones": ["Hips", "Leg.L"], "first": 1, "last": 20})
        self.assert_bones("Leg.L")
        self.press({"rule": "travels", "object": "Rig", "bone": "Hips", "frames": [1, 20], "least": 1})
        self.assert_bones("Hips")
        name = obj.animation_data.action.name
        self.press({"rule": "same_pose", "object": "Rig", "action": name, "frame": 1, "like": name, "like_frame": 20})
        self.assert_bones("Leg.L")
        self.press({"rule": "stride", "object": "Rig", "front": "Leg.R", "back": "Leg.L", "frame": 1, "least": 1})
        self.assert_bones("Leg.R", "Leg.L")
        self.press({"rule": "mirrored", "object": "Rig", "frames": [20, 1]})
        self.assert_bones("Leg.R")
        self.press({"rule": "travels", "object": "Rig", "bone": "Hips", "action": "Gone", "frames": [1, 20], "least": 1}, "CANCELLED")


class OddSceneTests(ShowMeCase):
    def bad_crate(self):
        obj = scenes.make_cylinder()
        other = scenes.make_box(name="Other", location=(3, 0, 0))
        other.select_set(True)
        bpy.context.view_layer.objects.active = other
        return obj, other

    def state(self):
        layer = bpy.context.view_layer
        return bpy.context.mode, layer.objects.active, [obj.select_get() for obj in layer.objects], list(bpy.context.tool_settings.mesh_select_mode)

    def assert_nothing_happens(self, check, words):
        """A report says why, and all stays as it was."""
        before = self.state()
        self.press(check, "CANCELLED")
        self.assertIn(words, self.message)
        self.assertEqual(self.state(), before)

    def test_the_problem_is_gone(self):
        obj, _other = self.bad_crate()
        scenes.delete_faces(obj, lambda face: len(face.verts) > 4)
        self.assert_nothing_happens(NGONS, "This problem is gone")

    def test_the_mesh_changed_since_the_check(self):
        """New faces come before the old ones in the mesh, so an old number would be wrong."""
        obj, _other = self.bad_crate()
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=5, y_segments=5, size=9)
        bm.from_mesh(obj.data)
        bm.to_mesh(obj.data)
        bm.free()
        self.press(NGONS)
        self.assert_parts("FACE", lambda at: 0.4 < abs(at[2]) < 0.6, 2)

    def test_the_object_is_gone(self):
        obj, _other = self.bad_crate()
        bpy.data.objects.remove(obj)
        self.assert_nothing_happens(NGONS, "can't be shown any more")
        self.assert_nothing_happens(CRATE, "can't be shown any more")

    def test_an_empty_mesh(self):
        obj, _other = self.bad_crate()
        obj.data.clear_geometry()
        self.assert_nothing_happens(NGONS, "can't be shown any more")

    def test_a_hidden_object(self):
        obj, _other = self.bad_crate()
        obj.hide_set(True)
        self.assert_nothing_happens(NGONS, "the eye on its line is closed")
        obj.hide_set(False)
        obj.hide_viewport = True
        self.assert_nothing_happens(NGONS, "Disable in Viewports")

    def test_a_collection_without_a_tick(self):
        obj, _other = self.bad_crate()
        home = bpy.data.collections.new("Away")
        bpy.context.scene.collection.children.link(home)
        home.objects.link(obj)
        bpy.context.scene.collection.objects.unlink(obj)
        bpy.context.view_layer.layer_collection.children["Away"].exclude = True
        self.assert_nothing_happens(NGONS, "has no tick")

    def test_an_object_that_can_not_be_selected(self):
        obj, _other = self.bad_crate()
        obj.hide_select = True
        self.assert_nothing_happens(NGONS, "In the tab Object, open Visibility and tick Selectable")

    def test_an_object_in_a_locked_collection(self):
        obj, _other = self.bad_crate()
        home = bpy.data.collections.new("Locked")
        bpy.context.scene.collection.children.link(home)
        home.objects.link(obj)
        bpy.context.scene.collection.objects.unlink(obj)
        home.hide_select = True
        self.assert_nothing_happens(NGONS, 'Click its collection "Locked" in the Outliner. In the tab Collection, open Visibility')

    def test_hidden_faces(self):
        obj, _other = self.bad_crate()
        caps = [face for face in obj.data.polygons if len(face.vertices) > 4]
        caps[0].hide = True
        top = tuple(caps[1].center)
        self.press(NGONS)
        self.assert_parts("FACE", near(*top), 1)
        self.assertEqual(self.message, '1 face of "Thing" is selected in Edit Mode. 1 more is hidden')
        self.assertEqual(sum(face.hide for face in bmesh.from_edit_mesh(obj.data).faces), 1)
        bpy.ops.object.mode_set(mode="OBJECT")
        for face in obj.data.polygons:
            face.hide = True
        self.assert_nothing_happens(NGONS, "Press Alt + H in Edit Mode")

    def test_hidden_bones(self):
        obj = rig()
        check = {"rule": "bones_posed", "rig": "Rig", "count": 1, "bones": ["Leg.L", "Leg.R"]}
        obj.pose.bones["Leg.L"].hide = True
        self.press(check)
        self.assert_bones("Leg.R")
        self.assertIn("1 more is hidden", self.message)
        group = obj.data.collections.new("Legs")
        group.assign(obj.data.bones["Leg.R"])
        group.is_visible = False
        self.assert_nothing_happens(check, "The bones to show are hidden")

    def test_from_every_mode(self):
        for mode in ("EDIT", "SCULPT", "VERTEX_PAINT", "WEIGHT_PAINT", "TEXTURE_PAINT"):
            for own in (True, False):
                with self.subTest(mode, own=own):
                    scenes.reset()
                    obj, other = self.bad_crate()
                    bpy.context.view_layer.objects.active = obj if own else other
                    bpy.ops.object.mode_set(mode=mode)
                    self.press(NGONS)
                    self.assert_parts("FACE", lambda at: abs(at[2]) > 0.4, 2)
                    self.assertEqual(other.mode, "OBJECT")
                    bpy.data.objects[NAME].scale.x = 2
                    self.press(CRATE)
                    self.assert_objects(NAME)

    def test_says_how_to_get_back_to_the_brushes(self):
        obj, _ = self.bad_crate()
        bpy.context.view_layer.objects.active = obj
        for mode, told in (("OBJECT", ""), ("EDIT", ""), ("SCULPT", "Sculpt Mode"), ("TEXTURE_PAINT", "Texture Paint"), ("WEIGHT_PAINT", "Weight Paint"), ("VERTEX_PAINT", "Vertex Paint")):
            with self.subTest(mode):
                bpy.ops.object.mode_set(mode=mode)
                self.press(NGONS)
                self.assertEqual("Ctrl + Z twice brings you back to" in self.message, bool(told), self.message)
                self.assertIn(told, self.message)

    def test_ctrl_z_leads_back_to_the_brushes(self):
        """As often as the message says, also when no step before kept the mode of the brush: then it ended in Object Mode, and once more took a stroke."""
        for mode in ("SCULPT", "TEXTURE_PAINT", "WEIGHT_PAINT", "VERTEX_PAINT"):
            for check, times in ((NGONS, 2), (CRATE, 1)):
                with self.subTest(mode, times=times):
                    scenes.reset()
                    obj, _ = self.bad_crate()
                    obj.scale.x = 2
                    bpy.context.view_layer.objects.active = obj
                    bpy.ops.ed.undo_push(message="The last thing that the learner did in Object Mode")
                    bpy.ops.object.mode_set(mode=mode)  # from a script, this keeps no step
                    self.press(check)
                    self.assertIn("Ctrl + Z twice brings" if times == 2 else "Ctrl + Z brings", self.message)
                    for _ in range(times):
                        bpy.ops.ed.undo()
                    self.assertEqual(bpy.context.object.mode, mode)

    def test_what_was_just_done_in_edit_mode_counts(self):
        obj = scenes.make_box()
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        bm = bmesh.from_edit_mesh(obj.data)
        bmesh.ops.delete(bm, geom=[bm.faces[:][0]], context="FACES_ONLY")
        add_face((2, 0, 0), (3, 0, 0), (3, 1, 0), (2, 1, 0), (1, 0.5, 0))(bm)
        self.press(NGONS)
        self.assert_parts("FACE", lambda at: at[0] > 1, 1)

    def test_an_object_left_in_edit_mode_while_another_is_active(self):
        obj, other = self.bad_crate()
        bpy.context.view_layer.objects.active = other
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.context.view_layer.objects.active = obj
        self.press(NGONS)
        self.assert_parts("FACE", lambda at: abs(at[2]) > 0.4, 2)
        self.assertEqual(other.mode, "OBJECT")

    def test_no_active_object(self):
        self.bad_crate()
        bpy.context.view_layer.objects.active = None
        self.press(NGONS)
        self.assert_parts("FACE", lambda at: abs(at[2]) > 0.4, 2)

    def test_a_linked_duplicate(self):
        obj, other = self.bad_crate()
        other.data = obj.data
        bpy.context.view_layer.objects.active = other
        bpy.ops.object.mode_set(mode="EDIT")
        self.press(NGONS)
        self.assert_parts("FACE", lambda at: abs(at[2]) > 0.4, 2)

    def test_data_from_another_file(self):
        self.bad_crate()
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "other.blend")
            bpy.data.libraries.write(path, {bpy.data.objects[NAME]})
            for what in ("objects", "meshes"):
                with self.subTest(what):
                    scenes.reset()
                    with bpy.data.libraries.load(path, link=True) as (source, target):
                        setattr(target, what, getattr(source, what))
                    [found] = getattr(target, what)
                    if what == "objects":
                        bpy.context.scene.collection.objects.link(found)
                    else:
                        scenes.add_object(NAME, found)
                    self.assert_nothing_happens(NGONS, "comes from another Blender file")
                    self.press({"rule": "stands_on_grid", "name": NAME})
                    self.assert_objects(NAME)

    def test_a_check_that_is_not_there(self):
        with mock.patch.object(lessons, "get_lesson", return_value={"checks": []}):
            self.assertEqual(bpy.ops.blearn.show_me(number=3), {"CANCELLED"})

    def test_one_undo_step(self):
        """Blender keeps which object is selected when Ctrl + Z leaves Edit Mode, so that comes back only for its own object."""
        obj, other = self.bad_crate()
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        other.select_set(False)
        bpy.ops.ed.undo_push(message="The last thing that the learner did")
        before = self.state()
        self.press(NGONS)
        self.assertNotEqual(self.state(), before)
        bpy.ops.ed.undo()
        self.assertEqual(self.state()[0], "OBJECT")
        self.assert_objects(NAME)

    def test_one_undo_step_for_objects_and_bones(self):
        rig()
        scenes.make_box().scale.x = 2
        other = scenes.make_box(name="Other")
        for check in (CRATE, {"rule": "free_controls", "rig": "Rig", "bones": ["Leg.L"]}):
            bpy.context.view_layer.objects.active = bpy.data.objects["Other"]
            for obj in bpy.context.view_layer.objects:
                obj.select_set(obj.name == other.name)
            bpy.ops.ed.undo_push(message="The last thing that the learner did")
            self.press(check)
            bpy.ops.ed.undo()
            self.assert_objects("Other")
            other = bpy.data.objects["Other"]

    def test_undo_brings_back_the_work_in_edit_mode(self):
        obj, other = self.bad_crate()
        bpy.ops.ed.undo_push(message="Start")
        bpy.ops.object.mode_set("EXEC_DEFAULT", True, mode="EDIT")
        bpy.ops.mesh.select_all("EXEC_DEFAULT", True, action="SELECT")
        bpy.ops.mesh.subdivide("EXEC_DEFAULT", True)
        self.press(NGONS)
        bpy.ops.ed.undo()
        self.assertEqual((bpy.context.mode, bpy.context.view_layer.objects.active.name), ("EDIT_MESH", "Other"))
        self.assertEqual(len(bmesh.from_edit_mesh(bpy.context.object.data).verts), 26)


class ViewportTests(ShowMeCase):
    """Background Blender has a window that nobody sees, so the view can be read. How it looks is checked by hand."""

    def setUp(self):
        super().setUp()
        bpy.ops.wm.read_factory_settings(use_empty=False)
        bpy.data.batch_remove([*bpy.data.objects])
        blearn.unregister()
        blearn.register()
        scenes.make_cylinder(location=(20, 0, 0))

    def test_the_view_goes_to_the_place(self):
        with in_viewport("UI"):
            self.press(NGONS)
        self.assertLess((view().view_location - bpy.data.objects[NAME].location).length, 0.1)
        self.assertLess(view().view_distance, 10)

    def test_an_object_does_not_fill_the_view(self):
        """What is wrong with its place, such as a gap, is beside it."""
        with in_viewport("UI"):
            self.press({"rule": "box_size", "name": NAME, "size": [9, 9, 9]})
        shown = view().view_distance
        with in_viewport():
            bpy.ops.view3d.view_selected()
        self.assertGreater(shown, 2 * view().view_distance)

    def test_a_face_underneath_is_seen_from_its_side(self):
        obj = bpy.data.objects[NAME]
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.triangulate(bm, faces=[max(bm.faces, key=lambda face: face.calc_center_median().z)])
        bm.to_mesh(obj.data)
        bm.free()
        with in_viewport("UI"):
            view().view_rotation = (1, 0, 0, 0)  # from the top
            self.press(NGONS)
        self.assertEqual(self.message, '1 face of "Thing" is selected in Edit Mode')
        self.assertLess((view().view_rotation @ Vector((0, 0, 1))).z, -0.3)
        # Not so close that the rest of the model is out of the picture.
        self.assertGreater(view().view_distance, 1.5)

    def test_says_when_the_model_covers_the_place(self):
        obj = bpy.data.objects[NAME]
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.create_cube(bm, size=5)
        bm.to_mesh(obj.data)
        bm.free()
        with in_viewport("UI"):
            self.press(NGONS)
        self.assertIn("press Alt + Z", self.message)

    def test_a_camera_that_is_locked_to_the_view_stays(self):
        eye = scenes.add_object("Eye", bpy.data.cameras.new("Eye"))
        bpy.context.scene.camera = eye
        with in_viewport("UI"):
            bpy.context.space_data.lock_camera = True
            view().view_perspective = "CAMERA"
            self.press(NGONS)
            bpy.context.space_data.lock_camera = False
        self.assertEqual(tuple(eye.location), (0, 0, 0))

    def test_who_looks_through_the_camera_stays_there(self):
        eye = scenes.add_object("Eye", bpy.data.cameras.new("Eye"))
        eye.location, eye.rotation_euler = (0, -2, 0.2), (math.radians(100), 0, 0)
        bpy.context.scene.camera = eye
        bpy.context.view_layer.update()
        check = {"rule": "camera_raised", "name": NAME, "at_least": 40, "at_most": 60}
        with in_viewport("UI"):
            view().view_perspective = "CAMERA"
            self.press(check)
            self.assert_objects("Eye")
            self.assertEqual(view().view_perspective, "CAMERA")
            # From anywhere else the view goes to the camera, and to any other thing also from there.
            self.press(NGONS)
            self.assertEqual(view().view_perspective, "PERSP")
            bpy.ops.object.mode_set(mode="OBJECT")
            view().view_location = (50, 50, 50)
            self.press(check)
        self.assertLess((view().view_location - eye.location).length, 2)

    def test_local_view(self):
        other = scenes.make_box(name="Other")
        bpy.context.view_layer.objects.active = other
        other.select_set(True)
        with in_viewport():
            bpy.ops.view3d.localview()
        with in_viewport("UI"):
            self.press(NGONS, "CANCELLED")
            self.assertIn("Local View", self.message)
        with in_viewport():
            bpy.ops.view3d.localview()


# The rules that work out a place for themselves. Those in places.WHOLE get theirs from the check.
WITH_A_PLACE = {
    "no_ngons", "only_quads", "no_doubled_vertices", "no_holes", "faces_outward", "no_loose_parts", "no_intersecting_faces",
    "no_crossed_faces", "no_sharp_edges", "ground_contacts", "top_coverage", "one_piece", "symmetric", "relief", "parts_at",
    "rings_between", "rings_round", "faces_off", "hugs", "uv_area", "uv_inside", "uv_no_overlap", "uv_stretch", "uv_whole_picture",
    "material_on_faces", "material_look", "mirror_one_side", "mirror_no_inner_faces", "stands_free", "objects_in_place", "each",
    "follows_rig", "region_follows", "below_follows", "none_above_follow", "bones_per_point", "weights_add_up", "bone_parents", "bones_inside",
    "arms_in_given_body", "bone_ends", "bones_mirrored", "free_controls", "joints_at", "keys_at", "loops", "holds_still", "same_pose", "mirrored", "stride",
    "scatter_on_ground", "scatter_keeps_off", "scatter_upright",
    "tube_thickness", "hangs_down", "touches", "triangle_budget", "ends_closed", "size_applied",
    "ground_size", "one_sheet", "flat_middle", "hills_round", "way_in", "soft_slopes",
    "kit_scale", "kit_on_grid", "kit_between", "openings", "opening_shape", "cutters_hidden",
    "one_palette", "palette_squares", "uv_shared_only_by_twins", "uv_even_density", "uv_margin", "one_painted_material", "painted_parts", "levels_lighter", "same_origin", "same_outline", "convex", "wraps",
    "arena_on_grid", "arena_stands", "arena_free", "arena_closed", "arena_way", "arena_material", "arena_scale",
    "hit_point_held", "hit_point_in_blade",
    "reference_pictures", "reference_lined_up", "reference_locked", "outline_fits", "hand_like_other",
    "turntable_round", "turntable_even", "turntable_sees", "clip_in_video",
    "shaded", "bones_used", "stands_in_arena",
    "fluid_domain", "fluid_flow", "fluid_effector", "fluid_size", "fluid_baked", "liquid_stays", "liquid_look",
    "gas_burns", "gas_dissolves", "fire_look",
    "pencil_object", "pencil_layers", "pencil_lines", "pencil_fills", "pencil_fill_inside", "pencil_flat", "pencil_over",
    "pencil_frames", "pencil_timing", "pencil_grows", "pencil_gone", "pencil_thickness", "pencil_at",
    "wall_thick", "wall_even", "wall_single", "wall_outside", "wall_around",
    "lattice_bound", "lattice_fits", "loops_for_bend", "model_bent", "bend_soft", "foot_flat",
    "body_holds", "bodies_apart", "fall_saved", "stands_first", "falls_down", "lies_on_ground",
    "cloth_pinned", "cloth_fine", "collides", "wind_blows", "still_mesh", "still_carried", "still_apart",
    "sims_fit", "breaks_now", "flies_now", "shot_sees",
    "limb_slim", "limb_tapers", "limb_bends", "limb_smooth",
    "rock_rough", "cage_open", "cage_bars", "cage_holds",
    "limb_slim", "limb_tapers", "limb_bends", "limb_smooth", "limb_tips", "limb_tips_thin", "coil_turns", "coil_closed", "coil_outward",
    "stack_kinds", "stack_order", "parts_joined", "model_size", "parts_closed", "parts_colored",
    "lineart_from", "lineart_draws", "lineart_kinds", "lineart_width", "lineart_ink",
    "speed_lines", "panel_frame", "other_moment",
}  # fmt: skip
# What such a rule says when the thing that it is about is not there, so that there is nothing to select.
NOTHING_THERE = (
    "No object named", "No light named", "There is no bone named", "There is no action named", "No point of", "The scene has no active camera",
    "are not in this scene any more", "has no UV map yet", "has no surface there", "is not where it was", "there is nothing of it", "There are 0 closed rings",
    "has no points where", "is a mesh, not a light", "All faces lie on one point",
    "There is no copy", "so no copy stands on it",
    "No collection named", "has no piece that is shown", "There is no surface to walk on", "No reference picture",
    "with a name that starts with", "This can be seen only when", "There is no Wind in this scene",
    "No collection named", "No armature named", "has no piece that is shown", "There is no surface to walk on",
    "There is no fluid domain", "Nothing gives off", "There is no water", "This file has never been saved",
)  # fmt: skip


NO_FACES = '" has no faces'  # lines alone, such as those of lesson 11-04


def load_starter(lesson):
    """The starter as the button loads it. A mesh gets the name that the lesson asks for, as after its first steps."""
    path = LESSONS[0].parent / "assets" / lesson["id"] / lesson["starter"]
    with bpy.data.libraries.load(str(path)) as (source, target):
        target.objects, target.actions = source.objects, source.actions
    for obj in target.objects:
        bpy.context.scene.collection.objects.link(obj)
    unnamed = [obj for obj in target.objects if obj.type == "MESH" and obj.name not in wanted(lesson)]
    for name, obj in zip([name for name in wanted(lesson) if name not in bpy.data.objects], unnamed):
        obj.name = name


def spoil(obj):
    """Do to a mesh what the rules look for: a turned face, a loose face with five corners, a loose edge and a doubled point."""

    def change(bm):
        far = 2 * max(vert.co.length for vert in bm.verts)
        faces = bm.faces[:]
        faces[-1].normal_flip()
        add_face(*((far + x, y, 0) for x, y in ((0, 0), (1, 0), (1.2, 0.5), (1, 1), (0, 1))))(bm)
        bm.verts.new(faces[0].verts[0].co)
        bm.edges.new((bm.verts.new((0, 0, far)), bm.verts.new((0, 0, 2 * far))))

    edit(obj, change)
    if not obj.data.uv_layers:
        obj.data.uv_layers.new()


class LessonTests(unittest.TestCase):
    """Every check of every lesson. A new lesson is tried by itself."""

    def setUp(self):
        self.lessons = [json.loads(path.read_text(encoding="utf-8")) for path in LESSONS]
        self.shown = set()

    def try_all(self, lesson, scene):
        """Each failed check of a rule with a place must have one, and the button must select something there."""
        for check in lesson["checks"]:
            ok, detail, place = checker.check_now(bpy.context, check)
            if ok:
                continue
            with self.subTest(lesson=lesson["id"], scene=scene, check=check["rule"], detail=detail):
                if check["rule"] in WITH_A_PLACE | set(places.WHOLE) and not any(words in detail for words in NOTHING_THERE) and not detail.endswith(NO_FACES):
                    self.assertIsNotNone(place)
                if place is None:
                    continue
                self.assertTrue(place.objects and all(name in bpy.context.scene.objects for name in place.objects))
                kind, message, changed = show_me.show(bpy.context, check)
                self.assertEqual((kind, changed), ("INFO", True), message)
                self.assertIn("selected in", message)
                self.shown.add(check["rule"])
                active = bpy.context.view_layer.objects.active
                self.assertEqual(active.name, place.objects[0])
                if place.kind == "OBJECT":
                    self.assertEqual({obj.name for obj in bpy.context.selected_objects}, set(place.objects))
                elif place.kind == "BONE":
                    self.assertEqual({bone.name for bone in active.pose.bones if bone.select}, set(place.parts))
                else:
                    bm = bmesh.from_edit_mesh(active.data)
                    parts = {"VERT": bm.verts, "EDGE": bm.edges, "FACE": bm.faces}[place.kind]
                    self.assertEqual({number for number, part in enumerate(parts) if part.select}, set(place.parts))
                if active.mode != "OBJECT":
                    bpy.ops.object.mode_set(mode="OBJECT")
                self.assertEqual(checker.check_now(bpy.context, check)[1], detail)

    def test_each_failed_check_shows_its_place(self):
        for lesson in self.lessons:
            for start in ("starter", "things with the right names"):
                for spoiled in (False, True):
                    scenes.reset()
                    if start != "starter":
                        fitting(lesson)
                    elif lesson.get("starter"):
                        load_starter(lesson)
                    else:
                        continue
                    for obj in bpy.context.scene.objects if spoiled else ():
                        obj.scale, obj.location.x = (1.5, 1, 1.2), obj.location.x + 1
                        if obj.type == "MESH" and obj.data.polygons:
                            spoil(obj)
                    bpy.context.view_layer.update()
                    self.try_all(lesson, f"{start}, spoiled" if spoiled else start)
        self.assertGreater(len(self.shown), 60, sorted(self.shown))

    def test_odd_things_with_the_right_names(self):
        """Never a Python error, and never a promise of something that then is not selected."""
        for lesson in self.lessons:
            for scene, thing in THINGS.items():
                scenes.reset()
                fill(lesson, thing)
                for hidden in (False, True):
                    for obj in bpy.context.scene.objects if hidden else ():
                        obj.hide_set(True)
                    for check in lesson["checks"]:
                        with self.subTest(lesson=lesson["id"], scene=scene, hidden=hidden, check=check["rule"]):
                            kind, message, changed = show_me.show(bpy.context, check)
                            self.assertTrue(message)
                            self.assertEqual(kind == "INFO", "selected in" in message)
                            self.assertTrue(changed or kind == "WARNING")
                            self.assertFalse(changed and hidden)


if __name__ == "__main__":
    unittest.main()
