"""Tests for the export and the proofs in solutions/common.py, with groups of all three kinds."""

import contextlib
import io
import json
import random
import sys
import tempfile
import unittest
from math import radians
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "solutions"))

import animating  # noqa: E402
import common  # noqa: E402
import panels  # noqa: E402
import shipping  # noqa: E402


def near(a, b):
    return abs(a - b) < 1e-4


def make_box(shuffle=None):
    """A box of 2 by 2 by 2 m, cut in half across x, as the active object."""
    common.reset_scene()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    parts = [*bm.verts, *bm.edges, *bm.faces]
    bmesh.ops.bisect_plane(bm, geom=parts, plane_co=(0, 0, 0), plane_no=(1, 0, 0))
    if shuffle is not None:
        order = random.Random(shuffle)
        for items in (bm.verts, bm.edges, bm.faces):
            items.sort(key=lambda _: order.random())
    weights = Vector((1000, 30, 1))
    bm.verts.sort(key=lambda vert: vert.co.dot(weights))
    bm.faces.sort(key=lambda face: face.calc_center_median().dot(weights))
    bm.normal_update()
    for items in (bm.verts, bm.edges, bm.faces):
        for item in items:
            item.select = False
    mesh = bpy.data.meshes.new("Box")
    bm.to_mesh(mesh)
    bm.free()
    box = bpy.data.objects.new("Box", mesh)
    bpy.context.scene.collection.objects.link(box)
    bpy.context.view_layer.objects.active = box
    return mesh


def is_cut(mesh, edge):
    return all(near(mesh.vertices[vertex].co.x, 0) for vertex in edge.vertices)


def is_tip(vert):
    return near(vert.co.x, 1) and near(vert.co.y, 1) and near(vert.co.z, 1)


def select_top_edge(mesh):
    """Select the edge along x at y = 1 and z = 1, which the cut has made two edges."""
    bpy.context.scene.tool_settings.mesh_select_mode = (False, True, False)
    for edge in mesh.edges:
        ends = [mesh.vertices[vertex].co for vertex in edge.vertices]
        edge.select = all(near(end.y, 1) and near(end.z, 1) for end in ends)


class ExportBuildTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "build.json"

    def export(self, shuffle=None, edges=None, verts=None, by_modifier=None):
        """The bytes of a build with the groups `end`, `rest`, `cut` and `tip`."""
        mesh = make_box(shuffle)
        end = [face.index for face in mesh.polygons if near(face.center.x, 1)]
        groups = {"end": end, "rest": [f.index for f in mesh.polygons if f.index not in end]}
        if edges is None:
            edges = {"cut": [edge.index for edge in mesh.edges if is_cut(mesh, edge)]}
        if verts is None:
            verts = {"tip": [vert.index for vert in mesh.vertices if is_tip(vert)]}
        shapes = {"box": [tuple(vert.co) for vert in mesh.vertices]}
        common.export_build(self.path, mesh, shapes, groups, edges, verts, by_modifier)
        return self.path.read_bytes()

    def refuses(self, message, action, *args, **kwargs):
        report = io.StringIO()
        with contextlib.redirect_stderr(report), self.assertRaises(SystemExit):
            action(*args, **kwargs)
        self.assertRegex(report.getvalue(), message)

    def test_writes_each_kind_of_group(self):
        build = json.loads(self.export())
        self.assertEqual([len(build["edgeGroups"]["cut"]), len(build["vertexGroups"]["tip"])], [4, 1])
        for a, b in build["edgeGroups"]["cut"]:
            self.assertLess(a, b)

    def test_the_order_blender_keeps_the_parts_in_does_not_matter(self):
        first = self.export()
        for seed in range(5):
            self.assertEqual(self.export(shuffle=seed), first)

    def test_no_new_keys_without_edge_and_vertex_groups(self):
        build = json.loads(self.export(edges={}, verts={}))
        self.assertEqual(sorted(build), ["faces", "groups", "shapes", "v"])

    def test_writes_what_a_modifier_makes_only_when_told(self):
        self.assertEqual(self.export(by_modifier={}), self.export())
        self.assertNotIn("byModifier", json.loads(self.export()))
        build = json.loads(self.export(by_modifier={"box": ["rest", "end"]}))
        self.assertEqual(build["byModifier"], {"box": ["end", "rest"]})

    def test_refuses_wrong_modifier_parts(self):
        for wrong in ({"ball": ["end"]}, {"box": []}, {"box": ["cut"]}, {"box": ["end", "end"]}):
            self.refuses("by_modifier of", self.export, by_modifier=wrong)

    def test_refuses_wrong_groups(self):
        self.refuses("edge group none is", self.export, edges={"none": []})
        self.refuses("edge group high is", self.export, edges={"high": [999]})
        self.refuses("vertex group twice is", self.export, verts={"twice": [1, 1]})
        self.refuses("more than one group", self.export, verts={"cut": [0]})

    def test_refuses_an_edge_without_a_face(self):
        mesh = make_box()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.edges.new([bm.verts.new((3, 0, 0)), bm.verts.new((4, 0, 0))])
        bm.to_mesh(mesh)
        bm.free()
        shapes = {"box": [tuple(vert.co) for vert in mesh.vertices]}
        groups = {"all": [face.index for face in mesh.polygons]}
        loose = {"loose": [len(mesh.edges) - 1]}
        self.refuses("no face has", common.export_build, self.path, mesh, shapes, groups, loose)

    def test_proves_a_loop_against_blenders_own_loop_select(self):
        build = json.loads(self.export())
        mesh = make_box()
        bpy.context.scene.tool_settings.mesh_select_mode = (False, True, False)
        next(edge for edge in mesh.edges if is_cut(mesh, edge)).select = True
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_edge_loop_multi()
        # The mesh itself does not know the selection until Edit Mode ends.
        self.refuses("Edit Mode", common.assert_group_selected, build, "cut", "box", mesh)
        bpy.ops.object.mode_set(mode="OBJECT")
        self.assertEqual(common.assert_group_selected(build, "cut", "box", mesh), 4)

    def test_proves_faces_and_vertices(self):
        build = json.loads(self.export())
        mesh = make_box()
        for face in mesh.polygons:
            face.select = near(face.center.x, 1)
        for vert in mesh.vertices:
            vert.select = is_tip(vert)
        self.assertEqual(common.assert_group_selected(build, "end", "box", mesh), 1)
        self.assertEqual(common.assert_group_selected(build, "tip", "box", mesh), 1)

    def test_proves_a_bevel_group_before_and_after(self):
        for segments in (1, 3):
            with self.subTest(segments=segments):
                after = make_box()
                select_top_edge(after)
                bpy.ops.object.mode_set(mode="EDIT")
                bpy.ops.mesh.bevel(offset=0.4, segments=segments)
                bpy.ops.object.mode_set(mode="OBJECT")
                strip = [face.index for face in after.polygons if face.select]
                self.assertEqual(len(strip), segments * 2)  # the cut halves the edge
                corners = {vertex for face in strip for vertex in after.polygons[face].vertices}
                shapes = {
                    "after": [tuple(vert.co) for vert in after.vertices],
                    # The strip folded onto the edge it grows from.
                    "before": [
                        (vert.co.x, 1, 1) if vert.index in corners else tuple(vert.co)
                        for vert in after.vertices
                    ],
                }
                groups = {"strip": strip}
                groups["rest"] = [f.index for f in after.polygons if f.index not in strip]
                keys = {key for face in strip for key in after.polygons[face].edge_keys}
                edges = {"edge": [e.index for e in after.edges if tuple(sorted(e.vertices)) in keys]}
                common.export_build(self.path, after, shapes, groups, edges)
                build = json.loads(self.path.read_text())
                common.assert_shape_matches(build, "after", after)
                common.assert_group_selected(build, "edge", "after", after)
                # Making a box starts a new scene, so what follows can't use the bevelled one.
                fresh = make_box()
                select_top_edge(fresh)
                common.assert_shape_matches(build, "before", fresh)
                self.assertEqual(common.assert_group_selected(build, "edge", "before", fresh), 2)

    def test_refuses_a_group_that_is_folded_away(self):
        build = json.loads(self.export())
        build["shapes"]["flat"] = [0.0] * len(build["shapes"]["box"])
        mesh = make_box()
        self.refuses("folded away", common.assert_group_selected, build, "cut", "flat", mesh)

    def test_refuses_a_group_that_is_not_the_selection(self):
        build = json.loads(self.export())
        mesh = make_box()
        self.refuses("group cut is not what", common.assert_group_selected, build, "cut", "box", mesh)
        self.refuses("no group nope", common.assert_group_selected, build, "nope", "box", mesh)

    def halves(self, by_modifier=True):
        """A build of the box with the groups `left` and `right`, where a modifier may make the left one."""
        mesh = make_box()
        groups = {
            "left": [face.index for face in mesh.polygons if face.center.x < 0],
            "right": [face.index for face in mesh.polygons if face.center.x > 0],
        }
        shapes = {"box": [tuple(vert.co) for vert in mesh.vertices]}
        made = {"box": ["left"]} if by_modifier else None
        common.export_build(self.path, mesh, shapes, groups, by_modifier=made)
        return json.loads(self.path.read_text())

    def right_half(self, mirror=True):
        """The right half of the box, open toward the middle, as the active object."""
        mesh = make_box()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        left = [face for face in bm.faces if face.calc_center_median().x < 0]
        bmesh.ops.delete(bm, geom=left, context="FACES")
        bm.to_mesh(mesh)
        bm.free()
        half = bpy.context.view_layer.objects.active
        if mirror:
            half.modifiers.new("Mirror", "MIRROR")
        bpy.context.view_layer.update()
        return half

    def test_proves_what_a_mirror_makes(self):
        build = self.halves()
        self.assertEqual(common.assert_modifier_faces(build, "box", self.right_half()), 5)

    def test_refuses_modifier_parts_that_blender_does_not_make(self):
        build = self.halves()
        self.refuses("only in the build", common.assert_modifier_faces, build, "box", self.right_half(mirror=False))
        # After Apply the other half is mesh.
        half = self.right_half()
        bpy.ops.object.modifier_apply(modifier="Mirror")
        self.refuses("only in the build", common.assert_modifier_faces, build, "box", half)

    def test_refuses_a_build_that_leaves_out_what_a_modifier_makes(self):
        build = self.halves(by_modifier=False)
        self.refuses("only made in Blender", common.assert_modifier_faces, build, "box", self.right_half())
        half = self.right_half()
        bpy.ops.object.modifier_apply(modifier="Mirror")
        self.assertEqual(common.assert_modifier_faces(build, "box", half), 0)
        bpy.ops.object.mode_set(mode="EDIT")
        self.refuses("Edit Mode", common.assert_modifier_faces, build, "box", half)
        bpy.ops.object.mode_set(mode="OBJECT")


def make_caged(level=1, modifier=True):
    """A cube with a Subdivision Surface modifier, and one mesh of its 6 faces and of the faces that Blender shows."""
    common.reset_scene()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    mesh = bpy.data.meshes.new("Cube")
    bm.to_mesh(mesh)
    cube = bpy.data.objects.new("Cube", mesh)
    bpy.context.scene.collection.objects.link(cube)
    bpy.context.view_layer.objects.active = cube
    if modifier:
        cube.modifiers.new("Subdivision", "SUBSURF").levels = level
    bpy.context.view_layer.update()
    shown = bpy.data.meshes.new_from_object(cube.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    both = bpy.data.meshes.new("Both")
    bm.from_mesh(shown)  # added to the cube that is in it
    bm.to_mesh(both)
    bm.free()
    groups = {"mesh": list(range(6)), "surface": list(range(6, len(both.polygons)))}
    return cube, both, groups


class CageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "build.json"

    refuses = ExportBuildTests.refuses

    def export(self, both, groups, **more):
        shapes = {"soft": [tuple(vert.co) for vert in both.vertices]}
        common.export_build(self.path, both, shapes, groups, **more)
        return json.loads(self.path.read_text())

    def test_writes_a_cage_and_smooth_shapes_only_when_told(self):
        _cube, both, groups = make_caged()
        self.assertEqual(sorted(self.export(both, groups, cage={}, smooth=[])), ["faces", "groups", "shapes", "v"])
        build = self.export(both, groups, by_modifier={"soft": ["surface"]}, cage={"soft": ["mesh"]}, smooth=["soft"])
        self.assertEqual([build["cage"], build["smooth"]], [{"soft": ["mesh"]}, ["soft"]])

    def test_refuses_a_wrong_cage_and_wrong_smooth_shapes(self):
        _cube, both, groups = make_caged()
        made = {"soft": ["surface"]}
        for wrong in ({"hard": ["mesh"]}, {"soft": []}, {"soft": ["none"]}, {"soft": ["mesh", "mesh"]}, {"soft": ["surface"]}):
            self.refuses("cage of", self.export, both, groups, by_modifier=made, cage=wrong)
        # Without a surface from a modifier there is nothing to be the cage of.
        self.refuses("cage of soft", self.export, both, groups, cage={"soft": ["mesh"]})
        for wrong in (["hard"], ["soft", "soft"]):
            self.refuses("smooth is", self.export, both, groups, smooth=wrong)

    def test_proves_a_cage_and_its_surface(self):
        cube, both, groups = make_caged()
        build = self.export(both, groups, by_modifier={"soft": ["surface"]}, cage={"soft": ["mesh"]})
        self.assertEqual(common.assert_cage_faces(build, "soft", cube), 6)
        self.assertEqual(common.assert_modifier_faces(build, "soft", cube), 24)

    def test_refuses_a_cage_that_is_not_the_mesh_or_that_still_shows(self):
        cube, both, groups = make_caged()
        made = {"by_modifier": {"soft": ["surface"]}}
        # The build does not say that the mesh is a cage.
        self.refuses("are a cage", common.assert_cage_faces, self.export(both, groups, **made), "soft", cube)
        build = self.export(both, groups, cage={"soft": ["mesh"]}, **made)
        # At level 0 the modifier shows the mesh as it is.
        cube.modifiers[0].levels = 0
        bpy.context.view_layer.update()
        self.refuses("still show", common.assert_cage_faces, build, "soft", cube)
        cube.modifiers[0].levels = 1
        cube.data.vertices[0].co.z += 0.5
        bpy.context.view_layer.update()
        self.refuses("cage is not the mesh", common.assert_cage_faces, build, "soft", cube)
        bpy.ops.object.mode_set(mode="EDIT")
        self.refuses("Edit Mode", common.assert_cage_faces, build, "soft", cube)
        bpy.ops.object.mode_set(mode="OBJECT")

    def test_a_mesh_that_shows_needs_no_cage(self):
        cube, both, groups = make_caged(modifier=False)
        self.assertEqual(common.assert_cage_faces(self.export(both, groups), "soft", cube), 0)


def add_cubes():
    """Three cubes in a row, named Red, Blue and Yellow. Nothing is selected or active."""
    common.reset_scene()
    for number, name in enumerate(["Red", "Blue", "Yellow"]):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(2 * number, 0, 0.5))
        bpy.context.object.name = name
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = None
    return {"red": "Red", "blue": "Blue", "yellow": "Yellow"}


def click(*names):
    """Select these objects only. The last one is the active object, as with Shift + Click."""
    bpy.ops.object.select_all(action="DESELECT")
    for name in names:
        bpy.data.objects[name].select_set(True)
        bpy.context.view_layer.objects.active = bpy.data.objects[name]


class UvTests(unittest.TestCase):
    """The proof of the UV Editor, on a cube of the Add menu, which has a UV map."""

    refuses = ExportBuildTests.refuses

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        common.reset_scene()
        bpy.ops.mesh.primitive_cube_add(size=1, location=(3, 0, 0))
        self.cube = bpy.context.object
        bpy.context.view_layer.update()
        mesh = self.cube.data
        corners = [tuple(self.cube.matrix_world @ vert.co) for vert in mesh.vertices]
        self.top = next(face.index for face in mesh.polygons if face.center.z > 0.4)
        side = next(edge.index for edge in mesh.edges if all(mesh.vertices[vertex].co.x > 0 and mesh.vertices[vertex].co.y > 0 for vertex in edge.vertices))
        material = bpy.data.materials.new("Material")
        mesh.materials.append(material)
        self.nodes = material.node_tree.nodes
        self.picture = bpy.data.images.new("Red", 4, 4)
        self.picture.pixels[:] = [1, 0, 0, 1] * 16
        path = Path(folder.name) / "build.json"
        groups = {"top": [self.top], "rest": [face.index for face in mesh.polygons if face.index != self.top]}
        images = {"red": common.picture_of(common.pixels_of(self.picture), 4)}
        common.export_build(path, mesh, {"cube": corners}, groups, edge_groups={"side": [side]}, uvs={"map": common.uvs_of(mesh)}, images=images)
        self.build = json.loads(path.read_bytes())

    def step(self, select=("top", "rest"), uv=None, mode="edit"):
        return {"mode": mode, "model": "cube", "select": list(select), "uv": {"map": "map"} if uv is None else uv}

    def edit(self, select_mode, wanted):
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type=select_mode)
        bm = bmesh.from_edit_mesh(self.cube.data)
        for item in (bm.faces if select_mode == "FACE" else bm.edges):
            item.select_set(item.index in wanted)
        bm.select_flush_mode()
        bmesh.update_edit_mesh(self.cube.data)

    def proves(self, step):
        return common.assert_uv(self.build, step, self.cube)

    def test_proves_the_map_and_the_selection(self):
        self.assertEqual(self.proves({"mode": "edit"}), 0)
        self.edit("FACE", [self.top])
        self.assertEqual(self.proves(self.step(["top"])), 6)
        self.refuses("Blender has \\[4, 4, 1\\]", self.proves, self.step(["rest"]))
        self.edit("EDGE", [self.build_edge()])
        self.assertEqual(self.proves(self.step(["side"])), 6)
        self.refuses("and Blender has", self.proves, self.step(["top"]))
        self.refuses("in Blender Cube is in EDIT", self.proves, self.step(["side"], mode="object"))
        bpy.ops.object.mode_set(mode="OBJECT")
        self.assertEqual(self.proves(self.step(mode="object")), 6)

    def build_edge(self):
        wanted = set(self.build["edgeGroups"]["side"][0])
        return next(edge.index for edge in self.cube.data.edges if set(edge.vertices) == wanted)

    def test_refuses_another_map_or_none(self):
        self.edit("FACE", range(6))
        self.refuses("shows no UV map", self.proves, self.step(uv={}))
        bpy.ops.uv.cube_project(cube_size=5)
        self.refuses("on the UV map, and Blender has it at", self.proves, self.step())
        bpy.ops.object.mode_set(mode="OBJECT")
        self.cube.data.uv_layers.remove(self.cube.data.uv_layers[0])
        self.refuses("shows a UV map", self.proves, self.step(mode="object"))
        self.assertEqual(self.proves(self.step(mode="object", uv={})), 0)

    def test_needs_uv_sync_selection_because_the_page_shows_all_faces(self):
        self.edit("FACE", [self.top])
        bpy.context.scene.tool_settings.use_uv_select_sync = False
        self.refuses("while UV Sync Selection is off", self.proves, self.step(["top"]))
        bpy.context.scene.tool_settings.use_uv_select_sync = True
        self.assertEqual(self.proves(self.step(["top"])), 6)

    def test_proves_the_picture_and_the_stretch(self):
        self.edit("FACE", range(6))
        with_picture = self.step(uv={"map": "map", "image": "red"})
        self.refuses("has the picture red", self.proves, with_picture)
        node = self.nodes.new("ShaderNodeTexImage")
        node.image = self.picture
        self.nodes.active = node
        self.assertEqual(self.proves(with_picture), 6)
        self.refuses("has no picture in the UV Editor", self.proves, self.step())
        # A picture that the learner chooses there takes the place of the node's.
        green = bpy.data.images.new("Green", 4, 4)
        self.refuses("has the picture red", common.assert_uv, self.build, with_picture, self.cube, "it", green)
        node.image = green
        self.assertEqual(common.assert_uv(self.build, with_picture, self.cube, "it", self.picture), 6)
        node.image = self.picture
        # Another kind of node that is active changes nothing.
        self.nodes.active = self.nodes["Principled BSDF"]
        self.assertEqual(self.proves(with_picture), 6)
        self.picture.pixels[:] = [0, 1, 0, 1] * 16
        self.refuses("has the picture red", self.proves, with_picture)
        self.nodes.remove(node)
        flat = self.step(uv={"map": "map", "stretch": True})
        self.assertEqual(self.proves(flat), 6)
        bpy.ops.object.mode_set(mode="OBJECT")
        for loop in self.cube.data.uv_layers.active.data:
            loop.uv.x = loop.uv.x + loop.uv.y * 0.5
        for places in self.build["uvs"]["map"]:
            places[::2] = [u + v * 0.5 for u, v in zip(places[::2], places[1::2])]
        bpy.ops.object.mode_set(mode="EDIT")
        self.refuses("nothing is stretched", self.proves, flat)


class ObjectsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "build.json"

    refuses = ExportBuildTests.refuses

    def export(self, objects, groups=None, **more):
        """Two boxes side by side as one mesh, with a group for each."""
        common.reset_scene()
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        made = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.translate(bm, verts=made["verts"], vec=(2, 0, 0))
        bm.faces.sort(key=lambda face: face.calc_center_median().x > 1)
        mesh = bpy.data.meshes.new("Boxes")
        bm.to_mesh(mesh)
        bm.free()
        shapes = {"row": [tuple(vert.co) for vert in mesh.vertices]}
        groups = groups or {"left": [0, 1, 2, 3, 4, 5], "right": [6, 7, 8, 9, 10, 11]}
        common.export_build(self.path, mesh, shapes, groups, objects=objects, **more)
        return json.loads(self.path.read_bytes())

    def test_writes_a_rig_and_weights(self):
        rig = {"object": "rig", "body": "fighter", "bones": ["right"], "roots": {}}
        build = self.export(None, rig=rig, weights={"row": [0.254] * 16})
        self.assertEqual((build["rig"], build["weights"]), (rig, {"row": [0.25] * 16}))
        for wrong in ({**rig, "object": "left"}, {**rig, "object": "fighter"}, {**rig, "bones": []}, {**rig, "bones": ["leg"]}):
            self.refuses("expected two names", self.export, None, rig=wrong)
        for weights in ({"row": [1]}, {"row": [2] * 16}, {"other": [1] * 16}):
            self.refuses("from 0 to 1", self.export, None, rig=rig, weights=weights)

    def test_writes_the_ball_at_the_root_of_each_bone(self):
        groups = {"left": [0, 1, 2, 3, 4, 5], "leg": [6, 7], "leg_root": [8, 9], "leg_tip": [10, 11]}
        rig = {"object": "rig", "body": "fighter", "bones": ["leg", "leg_root", "leg_tip"], "roots": {"leg": "leg_root"}}
        self.assertEqual(self.export(None, groups, rig=rig)["rig"], rig)
        self.assertEqual(self.export(None, groups, rig={**rig, "rootsIn": {}})["rig"], rig)
        other = {**rig, "rootsIn": {"row": {"leg": "leg_tip"}}}
        self.assertEqual(self.export(None, groups, rig=other)["rig"], other)
        for wrong in ({"roots": {"leg": "left"}}, {"roots": {"leg_root": "leg"}}, {"rootsIn": {"none": {"leg": "leg_tip"}}}):
            self.refuses("roots of the rig", self.export, None, groups, rig={**rig, **wrong})

    def test_writes_the_objects_in_the_order_given(self):
        self.assertEqual(self.export(["right", "left"])["objects"], ["right", "left"])
        self.assertEqual(self.export(["left"])["objects"], ["left"])

    def test_no_new_key_without_objects(self):
        for objects in (None, []):
            self.assertEqual(sorted(self.export(objects)), ["faces", "groups", "shapes", "v"])

    def test_refuses_objects_that_are_not_groups_of_their_own(self):
        self.refuses("expected different names", self.export, ["left", "middle"])
        self.refuses("expected different names", self.export, ["left", "left"])
        halves = {"left": [0, 1, 2], "rest": [3, 4, 5], "right": [6, 7, 8, 9, 10, 11]}
        self.assertEqual(self.export(["right"], halves)["objects"], ["right"])
        self.refuses(r"objects \['left'\] share vertices", self.export, ["left", "right"], halves)

    def test_reads_and_proves_the_nodes(self):
        material, shader = new_material()
        nodes, links = material.node_tree.nodes, material.node_tree.links
        ramp, picture = nodes.new("ShaderNodeValToRGB"), nodes.new("ShaderNodeTexImage")
        picture.image = bpy.data.images.new("Relief", 4, 4)
        picture.image.colorspace_settings.name = "Non-Color"
        links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
        shader.inputs["Roughness"].default_value = 0.25
        nodes.active = ramp

        def said(**more):
            """The picture as a lesson has it."""
            return {
                "nodes": [
                    {"name": "Image Texture", "title": "Relief", "at": [0, 90], "rows": [{"name": "Color", "side": "out", "type": "color"}, {"name": "Color Space", "value": "Non-Color"}], "more": True},
                    {"name": "Color Ramp", "at": [0, 0], "selected": True, "rows": [{"name": "Color", "side": "out", "type": "color"}, {"name": "Colors", "stops": [[0.0, "#000000"], [1.0, "#FFFFFF"]], "chosen": 1}], "more": True},
                    {"name": "Principled BSDF", "at": [200, 0], "rows": [{"name": "Base Color", "side": "in", "type": "color"}, {"name": "Roughness", "side": "in", "type": "value", "value": "0.250"}], "more": True},
                    {"name": "Material Output", "at": [400, 0], "rows": [{"name": "Surface", "side": "in", "type": "shader"}], "more": True},
                ],
                "wires": [["Principled BSDF", "BSDF", "Material Output", "Surface"], ["Color Ramp", "Color", "Principled BSDF", "Base Color"]],
                "point": [["Color Ramp", "Pos"]],
                **more,
            }

        self.assertEqual(common.assert_nodes({}, material), 0)
        self.assertEqual(common.assert_nodes({"nodes": said()}, material), 4)
        self.refuses("step s3 shows the wires", common.assert_nodes, {"nodes": said(wires=[])}, material, "step s3")
        self.refuses("has the nodes", common.assert_nodes, {"nodes": said(nodes=said()["nodes"][1:])}, material)
        shader.inputs["Roughness"].default_value = 0.5
        self.refuses("shows the node", common.assert_nodes, {"nodes": said()}, material)
        shader.inputs["Roughness"].default_value = 0.25
        nodes.active = picture
        self.refuses("as the active node, and in Blender that is Image Texture", common.assert_nodes, {"nodes": said()}, material)
        nodes.active = ramp
        ramp.color_ramp.elements[1].position = 0.5
        self.refuses("shows the node", common.assert_nodes, {"nodes": said()}, material)

    def test_reads_the_timeline(self):
        common.reset_scene()
        scene = bpy.context.scene
        bpy.ops.mesh.primitive_cube_add()
        cube = bpy.context.active_object
        scene.frame_end = 48
        step = {"timeline": {}}
        self.assertEqual(animating.timeline_of(step), {"frame": 1, "start": 1, "end": 48, "keys": []})
        for frame, height in ((1, 0), (13, 1)):
            scene.frame_set(frame)
            cube.location.z = height
            animating.insert_key()
        self.assertEqual(animating.timeline_of(step), {"frame": 13, "start": 1, "end": 48, "keys": [1, 13], "selected": [13]})
        # A copy stands still until it, and a clip has no playhead of its own.
        animating.copy_diamond(13, 10)
        found = {"start": 1, "end": 48, "keys": [1, 13, 23], "selected": [23], "holds": [[13, 23]]}
        self.assertEqual(animating.timeline_of({**step, "clip": "lift"}), found)
        animating.pick(1, 13)
        animating.slide(2)
        self.assertEqual(animating.timeline_of({**step, "clip": "lift"}), {**found, "keys": [3, 15, 23], "selected": [3, 15], "holds": [[15, 23]]})
        self.refuses("the other way around", animating.timeline_of, {"timeline": {"rows": [{"name": "Summary"}]}})
        # In the Graph Editor, the action and then its group are closed at first, and Shift + H leaves what is selected.
        step = {"graph": True, "timeline": {"rows": [{"name": "Cube", "depth": 0, "open": True}, {"name": "CubeAction", "depth": 1, "open": True}]}}
        with animating.graph_editor():
            closed = animating.timeline_of({"graph": True})
            self.assertEqual([(row["name"], row["open"]) for row in closed["rows"]], [("Cube", True), ("CubeAction", False)])
            self.assertEqual([(row["name"], row["open"]) for row in animating.timeline_of(step)["rows"][1:]], [("CubeAction", True), ("Object Transforms", False)])
            height = animating.curve_of(cube, "location", "Z")
            height.group.show_expanded_graph = True
            for curve in animating.curves_of(cube):
                curve.select = curve == height
            bpy.ops.graph.hide(unselected=True)
            rows = animating.timeline_of(step)["rows"]
        self.assertEqual([row["name"] for row in rows if row.get("lit")], ["Z Location"])
        self.assertEqual(sum(row.get("hidden", False) for row in rows), 8)
        # What is not selected has no diamonds, as with Only Show Selected.
        cube.select_set(False)
        self.assertEqual(animating.timeline_of({"timeline": {}})["keys"], [])

    def test_reads_and_proves_the_outliner(self):
        add_cubes()
        scene, layer = bpy.context.scene.collection, bpy.context.view_layer
        for title in ("Sorted", "Away"):
            scene.children.link(bpy.data.collections.new(title))
        for name, title in (("Red", "Sorted"), ("Yellow", "Away")):
            scene.objects.unlink(bpy.data.objects[name])
            bpy.data.collections[title].objects.link(bpy.data.objects[name])
        others = [obj for obj in scene.objects]
        bpy.data.objects["Red"].select_set(True)
        layer.objects.active = bpy.data.objects["Red"]
        first = {"name": "Scene Collection", "kind": "scene", "depth": 0}
        red = {"name": "Red", "kind": "mesh", "depth": 2, "selected": True, "active": True}
        plain = [{"name": obj.name, "kind": "mesh", "depth": 1} for obj in others]

        def line(name, **more):
            return {"name": name, "kind": "collection", "depth": 1, **more}

        yellow = {"name": "Yellow", "kind": "mesh", "depth": 2}
        self.assertEqual(common.outliner_rows(), [first, line("Sorted"), red, line("Away"), yellow, *plain])
        # An eye leaves the names in the list, and a tick that is gone takes them out of it.
        away = layer.layer_collection.children["Away"]
        away.hide_viewport = True
        self.assertEqual(common.outliner_rows()[3:5], [line("Away", hidden="eye"), yellow])
        away.hide_viewport, away.exclude = False, True
        rows = [first, line("Sorted"), red, line("Away", hidden="tick"), *plain]
        self.assertEqual(common.outliner_rows(), rows)
        self.assertEqual(common.assert_outliner({"id": "s1"}), 0)
        self.assertEqual(common.assert_outliner({"outliner": [first, {**rows[1], "point": "eye"}, *rows[2:]]}), len(rows))
        folded = [first, line("Sorted", folded=True), *rows[3:]]
        self.assertEqual(common.assert_outliner({"outliner": folded}), len(folded))
        self.refuses("the Outliner of step s2 has", common.assert_outliner, {"outliner": rows[:-1]}, "step s2")
        self.refuses("The first that differs", common.assert_outliner, {"outliner": [first, line("Crates"), *rows[2:]]})
        # A child is under its parent, and an object hidden with H has a closed eye.
        away.exclude = False
        bpy.data.objects["Yellow"].parent = bpy.data.objects["Red"]
        bpy.data.objects["Red"].hide_set(True)
        found = {row["name"]: row for row in common.outliner_rows()}
        self.assertEqual((found["Yellow"]["depth"], found["Red"]["hidden"]), (3, "eye"))

    def test_reads_and_proves_a_panel(self):
        add_cubes()
        obj = bpy.data.objects["Red"]
        bpy.context.view_layer.objects.active = obj
        mirror = obj.modifiers.new("Mirror", "MIRROR")
        mirror.use_clip = True
        axis = {"label": "Axis", "buttons": ["X", "Y", "Z"], "on": ["X"]}
        clip, merge = {"name": "Clipping", "tick": True}, {"label": "Merge", "tick": True, "number": "0.001 m"}
        head, more = {"header": "Mirror"}, {"more": True}
        found = panels.rows_of("Modifiers")
        self.assertEqual(found[:3], [{"button": "Add Modifier"}, head, axis])

        def shown(*rows, tab="Modifiers"):
            return {"panel": {"tab": tab, "rows": list(rows)}}

        self.assertEqual(panels.assert_panel({"id": "s1"}), 0)
        self.assertEqual(panels.assert_panel(shown(head, {**axis, "point": True}, more, clip, merge, more)), 6)
        self.refuses("leaves out rows without a sign before", panels.assert_panel, shown(head, axis, clip, more), "step 1")
        self.refuses("leaves out rows without a sign at its end", panels.assert_panel, shown(head, axis))
        self.refuses("has a sign for more rows before", panels.assert_panel, shown(head, more, axis, more))
        self.refuses("shows the row", panels.assert_panel, shown(head, more, merge, clip, more))
        self.refuses("shows the row", panels.assert_panel, shown(head, axis, more, {**clip, "name": "Clip"}, more))
        self.refuses("shows the tab Wrench", panels.assert_panel, shown(head, tab="Wrench"))
        mirror.use_clip = False
        self.refuses("shows the row {'name': 'Clipping', 'tick': True}", panels.assert_panel, shown(head, axis, more, clip, more))
        mirror.show_on_cage = False
        self.refuses("On Cage, and it is off", panels.assert_panel, shown({**head, "point": "cage"}, more))
        # A lesson and its scenes must name the same steps.
        self.refuses("there is a scene for", panels.assert_panels, {"steps": [{"id": "s1", **shown(head, more)}]}, {})

    def test_reads_the_boxes_of_visibility_in_cycles(self):
        add_cubes()
        render = bpy.context.scene.render
        self.addCleanup(setattr, render, "engine", render.engine)
        render.engine = "CYCLES"
        obj = bpy.data.objects["Red"]
        bpy.context.view_layer.objects.active = obj
        obj.hide_render = True
        # The box is the other way around than hide_render: no tick is not in the render.
        shown = [{"label": "Show In", "tick": True, "name": "Viewports"}, {"tick": False, "name": "Renders"}]
        found = panels.rows_of("Object", ["Visibility"])
        at = found.index(shown[0])
        self.assertEqual(found[at : at + 2], shown)
        obj.hide_render = False
        self.assertEqual(panels.rows_of("Object", ["Visibility"])[at + 1], {**shown[1], "tick": True})

    def test_reads_the_rows_of_a_constraint_from_its_script(self):
        bpy.ops.object.armature_add()
        rig = bpy.context.object
        rig.data.bones.active = rig.data.bones[0]
        limit = rig.pose.bones[0].constraints.new("LIMIT_ROTATION")
        limit.use_limit_x, limit.max_x = True, radians(150)
        rows = panels.rows_of("Bone Constraints")
        self.assertEqual(rows[:4], [{"button": "Add Bone Constraint"}, {"header": "Limit Rotation"}, {"label": "Limit X", "tick": True, "name": "Min", "number": "0°"}, {"name": "Max", "number": "150°"}])
        self.assertIn({"label": "Owner", "menu": "World Space"}, rows)
        # The panels that start closed show their title, and the box in it.
        rows = panels.rows_of("Bone")
        self.assertIn({"header": "Deform", "closed": True, "tick": True}, rows)
        self.assertIn({"label": "Envelope Distance", "number": "0.25 m"}, panels.rows_of("Bone", ["Deform"]))

    def test_reads_the_rows_of_a_camera_and_of_the_picture(self):
        bpy.ops.object.camera_add()
        bpy.context.object.data.lens = 85
        rows = panels.rows_of("Data")
        self.assertIn({"label": "Focal Length", "number": "85 mm"}, rows)
        self.assertIn({"header": "Depth of Field", "closed": True, "tick": False}, rows)
        self.assertIn({"label": "F-Stop", "number": "2.8"}, panels.rows_of("Data", ["Depth of Field"]))
        # With Cycles that part is another panel, whose script names the Render tab. It follows the panel it is in.
        render = bpy.context.scene.render
        self.addCleanup(setattr, render, "engine", render.engine)
        render.engine = "CYCLES"
        rows = panels.rows_of("Data", ["Depth of Field"])
        self.assertIn({"label": "F-Stop", "number": "2.8"}, rows[rows.index({"header": "Aperture", "inside": True}) :])
        self.assertNotIn({"header": "Aperture", "inside": True}, panels.rows_of("Render"))
        rows = panels.rows_of("Output")
        self.assertEqual(rows[:4], [{"header": "Format"}, {"label": "Resolution X", "number": "1920 px"}, {"label": "Y", "number": "1080 px"}, {"label": "%", "number": "100%"}])

    def test_reads_the_rows_of_a_light_of_the_world_and_of_the_render(self):
        bpy.ops.object.light_add(type="AREA")
        lamp = bpy.context.object.data
        lamp.energy, lamp.temperature, lamp.use_temperature = 150, 4000, True
        rows = panels.rows_of("Data")
        self.assertIn({"label": "Type", "buttons": ["Point", "Sun", "Spot", "Area"], "on": ["Area"]}, rows)
        self.assertIn({"label": "Temperature", "tick": True, "number": "4000 K"}, rows)
        self.assertIn({"label": "Power", "number": "150.000"}, rows)
        self.assertIn({"label": "Size", "number": "1 m"}, rows)
        step = {"panel": {"tab": "Data", "kind": "camera", "rows": [{"more": True}]}}
        self.refuses("Data tab of kind camera, and in Blender the active object is of kind light", panels.assert_panel, step)

        scene = bpy.context.scene
        scene.world = bpy.data.worlds.new("Night")
        scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0
        rows = panels.rows_of("World")
        at = rows.index({"header": "Surface"})
        self.assertEqual([row.get("label") for row in rows[at + 1 : at + 4]], ["Surface", "Color", "Strength"])
        self.assertEqual(rows[at + 3], {"label": "Strength", "number": "0.000"})

        self.assertEqual(panels.rows_of("Render")[:2], [{"label": "Render Engine", "menu": "EEVEE"}, {"header": "Sampling"}])
        scene.render.engine, scene.cycles.samples = "CYCLES", 128
        rows = panels.rows_of("Render")
        self.assertEqual(rows[:2], [{"label": "Render Engine", "menu": "Cycles"}, {"label": "Device", "menu": "CPU"}])
        at = rows.index({"header": "Render", "inside": True})
        self.assertIn({"label": "Max Samples", "number": "128"}, rows[at:])
        self.assertIn({"header": "Denoise", "inside": True, "closed": True, "tick": True}, rows[at:])

    def test_reads_the_rows_of_the_material_tab(self):
        add_cubes()
        obj = bpy.data.objects["Red"]
        bpy.context.view_layer.objects.active = obj
        obj.data.materials.clear()
        # An object without a material has an empty list and the button New.
        self.assertEqual(panels.rows_of("Material"), [{"slots": []}, {"material": ""}])
        wood, iron = bpy.data.materials.new("Wood"), bpy.data.materials.new("Iron")
        wood.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = common.linear_of("#8A5A2B")
        for material in (wood, None):
            obj.data.materials.append(material)
        slots = {"slots": [{"name": "Wood", "color": "#8A5A2B"}, {"name": ""}], "chosen": 1}
        obj.active_material_index = 1
        self.assertEqual(panels.rows_of("Material"), [slots, {"material": ""}])
        obj.active_material_index = 0
        bpy.data.objects["Blue"].data.materials.append(wood)
        wood.use_fake_user = True  # it does not count in the number beside the name
        rows = panels.rows_of("Material")
        self.assertEqual(rows[:4], [{**slots, "chosen": 0}, {"material": "Wood", "users": 2}, {"header": "Preview", "closed": True}, {"header": "Surface"}])
        self.assertEqual(rows[4:8], [{"label": "Surface", "node": "Principled BSDF"}, {"label": "Base Color", "color": "#8A5A2B"}, {"label": "Metallic", "number": "0.000"}, {"label": "Roughness", "number": "0.500"}])
        # The panels in a node start closed.
        emission = {"header": "Emission", "inside": True}
        self.assertIn({**emission, "closed": True}, rows)
        rows = panels.rows_of("Material", ["Emission"])
        at = rows.index(emission)
        self.assertEqual(rows[at + 1 : at + 3], [{"label": "Color", "color": "#FFFFFF"}, {"label": "Strength", "number": "0.000"}])
        self.refuses("Coat in Principled BSDF are not known", panels.rows_of, "Material", ["Coat"])

        # An Image Texture on Base Color, as the list behind the dot connects it.
        shader = wood.node_tree.nodes["Principled BSDF"]
        wood.node_tree.links.new(wood.node_tree.nodes.new("ShaderNodeTexImage").outputs["Color"], shader.inputs["Base Color"])
        linked = {"label": "Base Color", "node": "Image Texture"}
        rows = panels.rows_of("Material")
        self.assertEqual(rows[rows.index(linked) + 1], {"label": "Metallic", "number": "0.000"})
        shader.inputs["Base Color"].show_expanded = True
        rows = panels.rows_of("Material")
        self.assertEqual(rows[rows.index(linked) + 1], {"buttons": ["New", "Open"], "on": []})
        self.assertEqual(rows[0]["slots"][0], {"name": "Wood"})  # no single color

        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(panels.rows_of("Material")[2], {"buttons": ["Assign", "Select", "Deselect"], "on": []})

    def test_follows_the_panels_of_steps(self):
        add_cubes()
        obj = bpy.data.objects["Red"]
        bpy.context.view_layer.objects.active = obj
        obj.data.materials.clear()
        obj.data.materials.append(None)
        empty = {"tab": "Material", "before": True, "rows": [{"slots": [{"name": ""}], "chosen": 0}, {"material": "", "point": "New"}]}
        named = {"tab": "Material", "rows": [{"slots": [{"name": "Iron", "color": "#E7E7E7"}], "chosen": 0, "point": "Iron"}]}
        lesson = {"steps": [{"id": "s1"}, {"id": "s2", "panel": empty}, {"id": "s3", "panel": named}]}
        follow = panels.Follow(lesson)
        follow.seen("s1")  # the scene before s2
        obj.data.materials[0] = bpy.data.materials.new("Iron")
        self.refuses("nothing was compared with the panels of the steps .'s3'", follow.done)
        follow.seen("s2")
        follow.seen("s3")
        self.assertIn("2 steps show a panel", follow.done())
        self.refuses("step s2 shows the row", panels.Follow(lesson).seen, "s1")

    def test_reads_the_action_of_an_object_and_the_list_of_actions(self):
        add_cubes()
        obj = bpy.data.objects["Red"]
        bpy.context.view_layer.objects.active = obj
        # It starts closed, and without an action it has only the button New.
        self.assertIn({"header": "Animation", "closed": True}, panels.rows_of("Object"))
        rows = panels.rows_of("Object", ["Animation"])
        self.assertEqual(rows[rows.index({"header": "Animation"}) + 1 :][:1], [{"action": ""}])
        obj.keyframe_insert("location", frame=1)
        obj.animation_data.action.name = "Idle"
        bpy.data.actions.new("Test")
        kept = bpy.data.actions.new("Attack")
        kept.use_fake_user = True
        head, idle, slot = {"header": "Animation"}, {"action": "Idle", "shield": False}, {"slot": "Red"}
        listed = [{"item": "F Attack"}, {"item": "Idle"}, {"item": "0 Test"}]
        rows = panels.rows_of("Object", ["Animation"])
        self.assertEqual(rows[rows.index(head) :][:6], [head, idle, *listed, slot])

        def shown(*rows):
            return {"panel": {"tab": "Object", "rows": list(rows)}}

        self.assertEqual(panels.assert_panel(shown(head, {**idle, "point": "shield"}, slot)), 3)
        self.assertEqual(panels.assert_panel(shown(head, {**idle, "point": "list"}, *listed, slot)), 6)
        self.refuses("leaves out rows without a sign", panels.assert_panel, shown(head, idle, *listed[1:], slot))
        self.refuses("shows the row {'action': 'Idle', 'shield': True}", panels.assert_panel, shown(head, {**idle, "shield": True}, slot))
        self.refuses("leaves out rows without a sign", panels.assert_panel, shown(head, idle))
        bpy.data.objects["Blue"].animation_data_create().action = obj.animation_data.action
        self.refuses("more than one user", panels.rows_of, "Object", ["Animation"])

    def test_reads_the_export_window_with_its_settings(self):
        def titles(rows):
            return [(row["header"], row.get("closed", False)) for row in rows if "header" in row]

        rows = panels.rows_of("Export FBX")
        self.assertEqual(rows[0], {"menu": "Operator Presets", "plus": True})
        self.assertEqual(titles(rows), [("Include", False), ("Transform", False), ("Geometry", True), ("Armature", True), ("Animation", True)])
        self.assertIn({"label": "Limit to", "tick": False, "name": "Selected Objects"}, rows)
        self.assertIn({"label": "Apply Scalings", "menu": "All Local"}, rows)
        self.assertIn({"tick": False, "name": "Apply Transform", "warning": True}, rows)
        self.assertNotIn({"tick": True, "name": "Add Leaf Bones"}, rows)
        settings = {"use_selection": True, "object_types": {"MESH", "ARMATURE"}, "bake_anim": False}
        rows = panels.rows_of("Export FBX", ["Armature"], settings)
        self.assertIn({"label": "Limit to", "tick": True, "name": "Selected Objects"}, rows)
        self.assertIn({"label": "Object Types", "buttons": ["Empty", "Camera", "Lamp", "Armature", "Mesh", "Other"], "on": ["Armature", "Mesh"], "stacked": True}, rows)
        self.assertIn({"tick": True, "name": "Add Leaf Bones"}, rows)
        self.assertEqual(rows[-1], {"header": "Animation", "closed": True, "tick": False})
        # To look at the window writes no file, and the next export writes one again.
        step = {"panel": {"tab": "Export FBX", "rows": [{"header": "Animation", "tick": True, "point": "arrow"}, {"more": True}, {"tick": True, "name": "All Actions", "point": True}, {"more": True}]}}
        self.assertEqual(panels.assert_panel(step), 4)
        self.refuses("shows the row {'header': 'Animation', 'tick': True}", panels.assert_panel, step, "step 1", settings)

    def test_names_what_has_a_ring(self):
        rows = [{"header": "Animation", "tick": True, "point": "arrow"}, {"action": "Idle", "shield": True, "point": ["name", "shield"]}, {"label": "Limit to", "tick": True, "name": "Selected Objects", "point": True}, {"label": "Up", "menu": "Y Up"}]
        self.assertEqual(panels.rings_of({"tab": "Object", "point": True, "rows": rows}), {"Object", "arrow of Animation", "name", "shield", "Selected Objects"})

    def test_the_text_of_the_steps_sets_the_export_window(self):
        def step(name, text, *rows):
            return {"id": name, "text": text, **({"panel": {"tab": "Export FBX", "rows": list(rows)}} if rows else {})}

        more = {"more": True}
        include, transform = {"header": "Include"}, {"header": "Transform"}
        limit = {"label": "Limit to", "tick": True, "name": "Selected Objects", "point": True}
        steps = [
            step("s1", "Before the window is open, tick Selected Objects means nothing."),
            step("s2", "Choose File > Export > FBX (.fbx). Tick Selected Objects.", include, limit, more),
            step("s3", "Set Apply Scalings to FBX All. Leave Up at Y Up.", transform, more, {"label": "Apply Scalings", "menu": "FBX All", "point": True}, more, {"label": "Up", "menu": "Y Up", "point": True}, more),
        ]
        wanted = {"use_selection": True, "apply_scale_options": "FBX_SCALE_ALL"}
        self.assertIn("2 steps show the export window", shipping.prove_window({"steps": steps}, wanted))
        self.refuses("the proofs export with", shipping.prove_window, {"steps": steps}, {"use_selection": True})
        self.refuses("s3 uses", shipping.prove_window, {"steps": [*steps[:2], step("s3", steps[2]["text"])]}, wanted)
        self.refuses("says that Selected Objects is False", shipping.prove_window, {"steps": [*steps[:2], step("s3", "Selected Objects must be off.")]}, wanted)

    def test_proves_what_a_step_selects(self):
        names = add_cubes()
        self.assertIn("[]", common.assert_objects_selected({"id": "s1"}, names))
        self.assertIn("[]", common.assert_objects_selected({"select": []}, names))
        click("Red", "Yellow")
        line = common.assert_objects_selected({"select": ["yellow", "red"], "active": "yellow"}, names, "step s2")
        self.assertEqual(line, "step s2 selects what is selected in Blender: ['red', 'yellow'], active yellow")
        self.refuses("step s2 selects .*'blue'", common.assert_objects_selected, {"select": ["blue"]}, names, "step s2")
        self.refuses("with red active", common.assert_objects_selected, {"select": ["red", "yellow"], "active": "red"}, names)
        self.refuses("with None active", common.assert_objects_selected, {"select": ["red", "yellow"]}, names)

    def test_an_active_object_that_is_not_selected_has_no_lighter_outline(self):
        names = add_cubes()
        click("Red", "Blue")
        bpy.data.objects["Blue"].select_set(False)
        common.assert_objects_selected({"select": ["red"]}, names)
        self.refuses("active", common.assert_objects_selected, {"select": ["red"], "active": "blue"}, names)

    def test_a_deleted_object_is_not_selected(self):
        names = add_cubes()
        click("Blue")
        bpy.ops.object.delete()
        common.assert_objects_selected({"select": []}, names)
        self.refuses("'blue'", common.assert_objects_selected, {"select": ["blue"], "active": "blue"}, names)

if __name__ == "__main__":
    unittest.main()


def make_box_mesh():
    """A mesh of a box from -1 to 1, in the scene that is there."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    mesh = bpy.data.meshes.new("Box")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def new_material(color="#7A7D82", metallic=1.0, roughness=0.2):
    """A material as the New button makes it, with the three values a lesson sets."""
    common.reset_scene()
    material = bpy.data.materials.new("Paint")
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = common.linear_of(color)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return material, shader


class PaintTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "build.json"

    refuses = ExportBuildTests.refuses

    def test_hex_codes_come_back_as_they_were_typed(self):
        for code in ("#7A7D82", "#000000", "#FFFFFF", "#B5602D", "#3C3F45", "#010203"):
            self.assertEqual(common.hex_of(common.linear_of(code)), code)

    def test_reads_the_color_and_the_two_numbers_of_a_material(self):
        material, _shader = new_material()
        self.assertEqual(common.paint_of(material), {"color": "#7A7D82", "metallic": 1.0, "roughness": 0.2})
        fresh = bpy.data.materials.new("Fresh")
        self.assertEqual(common.paint_of(fresh), {"color": "#E7E7E7", "metallic": 0.0, "roughness": 0.5})

    def test_reading_a_material_leaves_nothing_behind(self):
        material, _shader = new_material()
        before = (len(material.node_tree.nodes), len(bpy.data.node_groups), len(bpy.data.materials))
        common.paint_of(material)
        self.assertEqual((len(material.node_tree.nodes), len(bpy.data.node_groups), len(bpy.data.materials)), before)

    def test_refuses_a_material_the_site_cannot_draw(self):
        material, shader = new_material()
        shader.inputs["Alpha"].default_value = 0.5
        self.refuses("Alpha", common.paint_of, material)

        material, shader = new_material()
        shader.inputs["Emission Strength"].default_value = 2
        self.refuses("Emission Strength", common.paint_of, material)

        material, shader = new_material()
        shader.distribution = "GGX"
        self.refuses("distribution", common.paint_of, material)

        material, shader = new_material()
        value = material.node_tree.nodes.new("ShaderNodeValue")
        material.node_tree.links.new(value.outputs[0], shader.inputs["Roughness"])
        self.refuses("Roughness", common.paint_of, material)

        material, shader = new_material()
        shader.mute = True
        self.refuses("switched off", common.paint_of, material)

        material, shader = new_material()
        diffuse = material.node_tree.nodes.new("ShaderNodeBsdfDiffuse")
        output = material.node_tree.nodes["Material Output"]
        material.node_tree.links.new(diffuse.outputs[0], output.inputs["Surface"])
        self.refuses("Diffuse BSDF", common.paint_of, material)

        material, shader = new_material()
        material.node_tree.nodes.remove(shader)
        self.refuses("Surface", common.paint_of, material)

    def textured(self, texture="ShaderNodeTexNoise", ramp=True, output="Color"):
        """The material on a box from -1 to 1, with a texture wired to Base Color, through a Color Ramp or not."""
        material, shader = new_material(metallic=0.0, roughness=0.8)
        box = bpy.data.objects.new("Box", make_box_mesh())
        bpy.context.scene.collection.objects.link(box)
        box.active_material = material
        nodes, links = material.node_tree.nodes, material.node_tree.links
        pattern = nodes.new(texture)
        source = pattern.outputs[output]
        if ramp:
            stops = nodes.new("ShaderNodeValToRGB")
            links.new(source, stops.inputs["Factor"])
            stops.color_ramp.elements[0].position = 0.45
            stops.color_ramp.elements[0].color = common.linear_of("#3C3F45")
            stops.color_ramp.elements[1].position = 0.55
            stops.color_ramp.elements[1].color = common.linear_of("#B5602D")
            source = stops.outputs["Color"]
        links.new(source, shader.inputs["Base Color"])
        bpy.context.view_layer.update()
        return material, box, pattern

    def test_reads_a_noise_texture_with_and_without_a_color_ramp(self):
        material, box, pattern = self.textured(ramp=False)
        clouds = {"pattern": "noise", "scale": 5.0, "box": [-1.0, -1.0, -1.0, 2.0, 2.0, 2.0], "metallic": 0.0, "roughness": 0.8}
        self.assertEqual(common.paint_of(material, box), clouds)
        material, box, pattern = self.textured()
        pattern.inputs["Scale"].default_value = 3
        rust = {**clouds, "scale": 3.0, "ramp": [[0.45, "#3C3F45"], [0.55, "#B5602D"]]}
        self.assertEqual(common.paint_of(material, box), rust)

    def test_reads_a_wave_texture_and_where_the_object_is(self):
        material, box, pattern = self.textured("ShaderNodeTexWave")
        pattern.bands_direction = "Z"
        pattern.inputs["Distortion"].default_value = 5
        box.location = (1, 2, 3)
        box.scale = (1, 1, 0.5)
        bpy.context.view_layer.update()
        paint = common.paint_of(material, box)
        self.assertEqual(paint["box"], [0.0, 1.0, 2.5, 2.0, 2.0, 1.0])
        # A shape in the object's own coordinates needs the box in those, also when the object is turned.
        box.rotation_euler.z = 0.5
        bpy.context.view_layer.update()
        self.assertEqual(common.paint_of(material, box, local=True)["box"], [-1.0, -1.0, -1.0, 2.0, 2.0, 2.0])
        self.assertEqual({key: paint[key] for key in ("pattern", "scale", "distortion", "along")}, {"pattern": "wave", "scale": 5.0, "distortion": 5.0, "along": "z"})
        # Both outputs of a wave carry the same values.
        material, box, pattern = self.textured("ShaderNodeTexWave", output="Factor")
        self.assertEqual(common.paint_of(material, box)["along"], "x")

    def test_reads_a_normal_map_and_refuses_what_the_site_cannot_draw(self):
        material, shader = new_material()
        box = bpy.data.objects.new("Box", make_box_mesh())
        bpy.context.scene.collection.objects.link(box)
        box.data.uv_layers.new(name="UVMap")
        nodes, links = material.node_tree.nodes, material.node_tree.links
        picture, node = nodes.new("ShaderNodeTexImage"), nodes.new("ShaderNodeNormalMap")
        picture.image = bpy.data.images.new("Relief", 4, 4)
        links.new(picture.outputs["Color"], node.inputs["Color"])
        links.new(node.outputs["Normal"], shader.inputs["Normal"])

        def read():
            return common.paint_of(material, box, image="wood", uv="map", normals="relief")

        self.refuses("not set to Non-Color", read)
        picture.image.colorspace_settings.name = "Non-Color"
        plain = common.hex_of(shader.inputs["Base Color"].default_value)
        finish = {name: round(shader.inputs[name.capitalize()].default_value, 4) for name in ("metallic", "roughness")}
        self.assertEqual(read(), {"color": plain, "normals": "relief", "uv": "map", **finish})
        self.refuses("needs an object with a UV map", common.paint_of, material, box)

        color = nodes.new("ShaderNodeTexImage")
        color.image = bpy.data.images.new("Wood", 4, 4)
        links.new(color.outputs["Color"], shader.inputs["Base Color"])
        self.assertEqual(read(), {"image": "wood", "normals": "relief", "uv": "map", **finish})
        node.inputs["Strength"].default_value = 0.5
        self.refuses("Strength on Normal Map", read)
        node.inputs["Strength"].default_value = 1
        links.new(nodes.new("ShaderNodeTexNoise").outputs["Color"], shader.inputs["Base Color"])
        self.refuses("only with one color or a picture", read)
        links.new(nodes.new("ShaderNodeBump").outputs["Normal"], shader.inputs["Normal"])
        self.refuses("can only draw a Normal Map", read)

    def test_refuses_a_texture_the_site_cannot_draw(self):
        material, box, _pattern = self.textured()
        self.refuses("needs the object", common.paint_of, material)

        material, box, _pattern = self.textured(output="Factor")
        self.refuses("Factor from the Noise Texture", common.paint_of, material, box)

        material, box, pattern = self.textured()
        pattern.inputs["Detail"].default_value = 5
        self.refuses("Detail on Noise Texture", common.paint_of, material, box)

        material, box, pattern = self.textured()
        pattern.noise_dimensions = "2D"
        self.refuses("noise_dimensions", common.paint_of, material, box)

        material, box, pattern = self.textured()
        place = material.node_tree.nodes.new("ShaderNodeTexCoord")
        material.node_tree.links.new(place.outputs["Object"], pattern.inputs["Vector"])
        self.refuses("Vector on Noise Texture", common.paint_of, material, box)

        material, box, pattern = self.textured("ShaderNodeTexWave")
        pattern.wave_type = "RINGS"
        self.refuses("wave_type", common.paint_of, material, box)

        material, box, pattern = self.textured("ShaderNodeTexWave")
        pattern.bands_direction = "DIAGONAL"
        self.refuses("DIAGONAL bands", common.paint_of, material, box)

        material, box, _pattern = self.textured("ShaderNodeTexChecker")
        self.refuses("Checker Texture", common.paint_of, material, box)

        material, box, pattern = self.textured()
        pattern.mute = True
        self.refuses("switched off", common.paint_of, material, box)

        material, box, _pattern = self.textured()
        box.rotation_euler.z = 0.5
        bpy.context.view_layer.update()
        self.refuses("turned", common.paint_of, material, box)

    def test_refuses_a_color_ramp_the_site_cannot_draw(self):
        def ramp_of(material):
            return next(node for node in material.node_tree.nodes if node.bl_idname == "ShaderNodeValToRGB")

        material, box, _pattern = self.textured()
        ramp_of(material).color_ramp.elements.new(0.5)
        self.refuses("Color Ramp that the site can't draw", common.paint_of, material, box)

        material, box, _pattern = self.textured()
        ramp_of(material).color_ramp.interpolation = "CONSTANT"
        self.refuses("CONSTANT", common.paint_of, material, box)

        material, box, _pattern = self.textured()
        ramp_of(material).color_ramp.elements[0].color[3] = 0.5
        self.refuses("Color Ramp that the site can't draw", common.paint_of, material, box)

        material, box, _pattern = self.textured()
        shader = material.node_tree.nodes["Principled BSDF"]
        material.node_tree.links.new(ramp_of(material).outputs["Alpha"], shader.inputs["Base Color"])
        self.refuses("gives Alpha", common.paint_of, material, box)

    def export(self, paints):
        mesh = make_box()
        end = [face.index for face in mesh.polygons if near(face.center.x, 1)]
        groups = {"end": end, "rest": [f.index for f in mesh.polygons if f.index not in end]}
        corners = [tuple(vert.co) for vert in mesh.vertices]
        common.export_build(self.path, mesh, {"box": corners, "same": corners}, groups, paints=paints)
        return json.loads(self.path.read_bytes())

    def test_writes_the_paints_only_when_told(self):
        self.assertNotIn("paints", self.export(None))
        self.assertNotIn("paints", self.export({}))
        iron = {"color": "#7A7D82", "metallic": 1.0, "roughness": 0.2}
        red = {"color": "#FF0000", "metallic": 0.0, "roughness": 0.5}
        build = self.export({"box": {"*": iron, "end": red}})
        self.assertEqual(build["paints"], {"box": {"*": iron, "end": red}})

    def test_writes_a_pattern_as_it_was_read(self):
        material, box, _pattern = self.textured()
        rust = common.paint_of(material, box)
        self.assertEqual(self.export({"same": {"end": rust}})["paints"], {"same": {"end": rust}})

    def test_refuses_a_pattern_whose_box_is_not_round_its_faces(self):
        material, box, _pattern = self.textured()
        box.location.x = 1.5
        bpy.context.view_layer.update()
        elsewhere = common.paint_of(material, box)
        self.refuses("same coordinates", self.export, {"same": {"*": elsewhere}})
        # Only the faces that wear it count, and the box reaches the end of the shape.
        self.export({"same": {"end": elsewhere}})
        self.export({"same": {"*": elsewhere, "rest": {"color": "#FF0000", "metallic": 0.0, "roughness": 0.5}}})

    def test_refuses_wrong_paints(self):
        iron = {"color": "#7A7D82", "metallic": 1.0, "roughness": 0.2}
        rust = {"pattern": "noise", "scale": 3.0, "box": [0, 0, 0, 1, 1, 1], "ramp": [[0.45, "#3C3F45"], [0.55, "#B5602D"]], "metallic": 1.0, "roughness": 0.2}
        for wrong in (
            {"ball": {"*": iron}},
            {"box": {}},
            {"box": {"side": iron}},
            {"box": {"*": {**iron, "color": "gray"}}},
            {"box": {"*": {**iron, "color": "#7a7d82"}}},
            {"box": {"*": {**iron, "metallic": 2}}},
            {"box": {"*": {**iron, "roughness": "0.2"}}},
            {"box": {"*": {"color": "#7A7D82"}}},
            {"box": {"*": {**iron, "glow": 1}}},
            {"box": {"*": {**rust, "pattern": "voronoi"}}},
            {"box": {"*": {**rust, "color": "#7A7D82"}}},
            {"box": {"*": {**rust, "box": [0, 0, 0, 1, 1, 0]}}},
            {"box": {"*": {**rust, "ramp": [[0.55, "#000000"], [0.45, "#FFFFFF"]]}}},
            {"box": {"*": {**rust, "ramp": [[0.5, "#000000"]]}}},
            {"box": {"*": {**rust, "distortion": 5}}},
            {"box": {"*": {**rust, "pattern": "wave"}}},
        ):
            self.refuses("paints of", self.export, wrong)


class SeamTests(unittest.TestCase):
    """Seams, and the shapes that a blend passes through."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "build.json"

    refuses = ExportBuildTests.refuses

    def export(self, **options):
        self.mesh = make_box()
        cut = [edge.index for edge in self.mesh.edges if is_cut(self.mesh, edge)]
        corners = [tuple(vert.co) for vert in self.mesh.vertices]
        common.export_build(
            self.path, self.mesh, {"box": corners, "same": corners, "way": corners},
            {"all": [face.index for face in self.mesh.polygons]}, {"cut": cut}, **options,
        )
        return json.loads(self.path.read_bytes())

    def test_writes_them_only_when_told(self):
        build = self.export()
        self.assertNotIn("seams", build)
        self.assertNotIn("between", build)
        build = self.export(seams={"box": ["cut"]}, between={"box": {"same": ["way"]}})
        self.assertEqual(build["seams"], {"box": ["cut"]})
        self.assertEqual(build["between"], {"box": {"same": ["way"]}})

    def test_refuses_wrong_ones(self):
        for wrong in ({"ball": ["cut"]}, {"box": []}, {"box": ["all"]}, {"box": ["cut", "cut"]}):
            self.refuses("seams of", self.export, seams=wrong)
        for wrong in ({"ball": {"same": ["way"]}}, {"box": {"ball": ["way"]}}, {"box": {"same": []}}, {"box": {"same": ["ball"]}}):
            self.refuses("between", self.export, between=wrong)

    def test_the_seams_must_be_the_ones_in_blender(self):
        build = self.export(seams={"box": ["cut"]})
        self.refuses("the seams of box are not", common.assert_seams, build, "box", self.mesh)
        for edge in self.mesh.edges:
            edge.use_seam = is_cut(self.mesh, edge)
        self.assertEqual(common.assert_seams(build, "box", self.mesh), 4)
        self.refuses("the seams of same are not", common.assert_seams, build, "same", self.mesh)
        self.mesh.edges[0].use_seam = not self.mesh.edges[0].use_seam
        self.refuses("the seams of box are not", common.assert_seams, build, "box", self.mesh)
