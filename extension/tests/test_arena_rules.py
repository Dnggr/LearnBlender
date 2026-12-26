"""Tests of the rules about a whole arena: one right scene and several wrong ones for each rule."""

import math
import tempfile
import time
import unittest
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix

import scenes
from blearn import checker, show_me

RUINS, GROUND = "Ruins", "Ground"


def ground(height=lambda x, y: 0, size=20):
    """A sheet with a point on each meter."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=size, y_segments=size, size=size / 2)
    for vert in bm.verts:
        vert.co.z = height(vert.co.x, vert.co.y)
    return scenes._placed(bm, GROUND, (0, 0, 0))


def piece(name, size, at=(0, 0, 0), turn=0):
    """A box with its origin in a bottom corner, in the collection Ruins."""
    obj = scenes.make_box(size=(1, 1, 1), name=name)
    obj.data.transform(Matrix.Diagonal((*size, 1)) @ Matrix.Translation((0.5, 0.5, 0.5)))
    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name="UVMap")
    obj.location, obj.rotation_euler.z = at, math.radians(turn)
    return into(obj)


def into(obj):
    held = bpy.data.collections.get(RUINS)
    if held is None:
        held = bpy.data.collections.new(RUINS)
        bpy.context.scene.collection.children.link(held)
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    held.objects.link(obj)
    return obj


def copy(obj, at, turn=0):
    other = bpy.data.objects.new(obj.name, obj.data)
    other.location, other.rotation_euler.z = at, math.radians(turn)
    return into(other)


def arena():
    """Walls of 2 m on three sides of the ground, with a gate of 2 m at the back and an open front."""
    ground()
    wall = piece("Wall", (2, 0.5, 2), (-6, 6, 0))
    for x in (-4, 2, 4):
        copy(wall, (x, 6, 0))
    for y in (4, 2, 0, -2, -4):
        copy(wall, (-6, y, 0), 90)
        copy(wall, (6.5, y, 0), 90)
    beam = piece("Beam", (4, 0.5, 0.5), (-2, 6, 2))
    post = piece("Post", (0.5, 0.5, 2), (-2, 6, 0))
    copy(post, (1.5, 6, 0))
    return wall, beam, post


def stones(places, size=0.3):
    """The ground with a node group that puts a stone on each of these places."""
    stone = scenes.make_box(size=(size,) * 3, name="Stone", location=(0, -14, 0))
    points = scenes.add_object("Points", bpy.data.meshes.new("Points"))
    points.data.from_pydata([(*place, 0.1) if len(place) == 2 else place for place in places], [], [])
    points.hide_render = True
    points.hide_set(True)
    tree = bpy.data.node_groups.new("Rubble", "GeometryNodeTree")
    for way in ("INPUT", "OUTPUT"):
        tree.interface.new_socket("Geometry", in_out=way, socket_type="NodeSocketGeometry")
    start, end, join, copies = (tree.nodes.new(kind) for kind in ("NodeGroupInput", "NodeGroupOutput", "GeometryNodeJoinGeometry", "GeometryNodeInstanceOnPoints"))
    for obj, socket in ((points, "Points"), (stone, "Instance")):
        info = tree.nodes.new("GeometryNodeObjectInfo")
        info.inputs["Object"].default_value = obj
        tree.links.new(info.outputs["Geometry"], copies.inputs[socket])
    tree.links.new(start.outputs[0], join.inputs[0])
    tree.links.new(copies.outputs[0], join.inputs[0])
    tree.links.new(join.outputs[0], end.inputs[0])
    bpy.data.objects[GROUND].modifiers.new("GeometryNodes", "NODES").node_group = tree
    return tree


def around(count, radius=8):
    return [(radius * math.cos(math.tau * number / count), radius * math.sin(math.tau * number / count)) for number in range(count)]


def rope(depth=0.05, at=(0, 5.95, 1.8), name="Rope"):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions, data.bevel_depth, data.bevel_resolution = "3D", depth, 1
    points = data.splines.new("POLY").points
    points.add(4)
    for number, point in enumerate(points):
        point.co = (number - 2, 0, 0.2 * (number - 2) ** 2 - 0.8, 1)
    obj = bpy.data.objects.new(name, data)
    obj.location = at
    return into(obj)


def picture(name="Palette"):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    node = material.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.new(name, 8, 8)
    node.image.pixels = [0.4, 0.4, 0.4, 1] * 64
    node.image.pack()
    material.node_tree.links.new(node.outputs["Color"], material.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    return material


class ArenaRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def check(self, rule, detail="", shows=None, modes=("OBJECT", "EDIT"), active=None, **options):
        """In Object Mode and in Edit Mode the rule says the same, and Show me selects `shows`."""
        bpy.context.view_layer.update()
        for mode in modes:
            meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH" and obj.visible_get()]
            if meshes:
                bpy.context.view_layer.objects.active = active or meshes[0]
                bpy.ops.object.mode_set(mode=mode)
            with self.subTest(rule, mode=mode):
                ok, found, place = checker.check_now(bpy.context, {"rule": rule, **options})
                self.assertEqual((ok, found), (not detail, detail))
                self.assertEqual(set(place.objects) if place else set(), set(shows or ()))
            if meshes:
                bpy.ops.object.mode_set(mode="OBJECT")
        if shows:
            self.assertEqual(show_me.show(bpy.context, {"rule": rule, **options})[0], "INFO")

    def test_pieces(self):
        wall, beam, _post = arena()
        rule = {"collection": RUINS, "at_least": 17, "kinds": 3}
        self.check("arena_pieces", **rule)
        self.check("arena_pieces", f'"{RUINS}" holds 17 pieces, needs 18', **{**rule, "at_least": 18})
        self.check("arena_pieces", f'"{RUINS}" holds 3 different pieces, needs 4', **{**rule, "kinds": 4})
        # A rope is a kind of its own, also while it is a curve.
        rope()
        self.check("arena_pieces", **{**rule, "kinds": 4})
        other = copy(beam, (0, 8, 0))
        other.data = other.data.copy()
        self.check("arena_pieces", f'"{other.name}" looks like "Beam", but it has a mesh of its own', {other.name}, **rule)
        other.data = beam.data
        twin = copy(wall, wall.location)
        self.check("arena_pieces", f'"Wall" and "{twin.name}" are in the same place, so you see only one', {twin.name}, **rule)

    def test_pieces_need_the_collection(self):
        ground()
        self.check("arena_pieces", f'No collection named "{RUINS}" in this scene', collection=RUINS, at_least=1, kinds=1)
        into(scenes.make_box(name="Figure"))
        self.check("arena_pieces", f'The collection "{RUINS}" has no piece that is shown', collection=RUINS, at_least=1, kinds=1)

    def test_on_grid(self):
        wall, beam, post = arena()
        self.check("arena_on_grid", collection=RUINS)
        # One piece in four may lie as it likes.
        beam.rotation_euler.z = 0.4
        post.location.x += 0.13
        self.check("arena_on_grid", collection=RUINS)
        walls = [obj for obj in bpy.data.objects if obj.data == wall.data][:4]
        for obj in walls:
            obj.location.y += 0.2
        shown = {beam.name, post.name, *(obj.name for obj in walls)}
        self.check("arena_on_grid", f'6 of 17 pieces are not on the grid. "{wall.name}" is 20 cm beside a line', shown, collection=RUINS)

    def test_stands(self):
        wall, beam, _post = arena()
        rule = {"collection": RUINS, "ground": GROUND}
        self.check("arena_stands", **rule)
        # On another piece, and beside its edge by a little.
        top = copy(wall, (-6, 6, 2))
        self.check("arena_stands", **rule)
        top.location.z = 2.4
        self.check("arena_stands", f'"{top.name}" hangs in the air', {top.name}, **rule)
        higher = copy(wall, (-6, 6, 4.4))
        self.check("arena_stands", f'"{top.name}" and 1 more hang in the air', {top.name, higher.name}, **rule)
        for obj in (top, higher):
            bpy.data.objects.remove(obj)
        beam.location = (0, 0, -0.4)
        self.check("arena_stands", '"Beam" is mostly under the ground', {"Beam"}, **rule)
        beam.location = (0, -14, 0)
        self.check("arena_stands", '"Beam" stands beside the ground, over nothing', {"Beam"}, **rule)

    def test_what_is_thin_may_hang(self):
        arena()
        rule = {"collection": RUINS, "ground": GROUND}
        banner = piece("Banner", (1, 0.04, 1.2), (-5, 5.96, 0.6))
        self.check("arena_stands", **rule)
        banner.location.y = 5.5
        self.check("arena_stands", '"Banner" hangs in the air', {"Banner"}, **rule)
        bpy.data.objects.remove(banner)
        rope()
        self.check("arena_stands", **rule)
        bpy.data.objects["Rope"].location.y = 3
        self.check("arena_stands", '"Rope" hangs in the air', {"Rope"}, **rule)

    def test_stands_on_a_slope(self):
        ground(lambda x, y: 0.2 * x)
        # The low side of a wall is in the hill, and the other touches it.
        piece("Wall", (2, 0.5, 2), (0, 0, 0))
        self.check("arena_stands", collection=RUINS, ground=GROUND)

    def test_free(self):
        wall, beam, _post = arena()
        rule = {"ground": GROUND, "radius": 4}
        self.check("arena_free", **rule)
        # A slab of 20 cm is a step, and a roof of 2.5 m is over his head.
        slab = piece("Slab", (4, 4, 0.2), (-2, -2, 0))
        roof = piece("Roof", (4, 4, 0.2), (-2, -2, 2.5))
        self.check("arena_free", **rule)
        roof.location.z = 1.5
        self.check("arena_free", '"Roof" stands in the middle', {"Roof"}, **rule)
        bpy.data.objects.remove(roof)
        # As thin as a stick, between the places that are looked at.
        stick = piece("Stick", (0.02, 0.02, 1.5), (1.03, 0.67, 0))
        self.check("arena_free", '"Stick" stands in the middle', {"Stick"}, **rule)
        beam.location = (0, 0, 0)
        self.check("arena_free", '"Beam" and 1 more stand in the middle', {"Beam", "Stick"}, **rule)
        for obj in (stick, slab):
            bpy.data.objects.remove(obj)
        beam.location = (-2, 6, 2)
        stones([*around(12), (1, 1)])
        self.check("arena_free", "1 of 13 stones lies in the middle, less than 4 m from the center", {GROUND}, **rule)

    def test_free_wants_flat_ground(self):
        ground(lambda x, y: 0.12 * x)
        self.check("arena_free", "Within 4 m of the middle the floor goes up and down by 96 cm. The fighter can step over 30 cm", {GROUND}, ground=GROUND, radius=4)
        scenes.reset()
        ground(size=20)
        obj = bpy.data.objects[GROUND]
        scenes.delete_faces(obj, lambda face: face.calc_center_median().xy.length < 1.5)
        self.check("arena_free", "There is no ground in a part of the middle", {GROUND}, ground=GROUND, radius=4)
        scenes.delete_faces(obj, lambda face: face.calc_center_median().xy.length < 6)
        self.check("arena_free", f'"{GROUND}" has a hole in the middle', {GROUND}, ground=GROUND, radius=4)

    def test_the_figure_is_not_in_its_own_way(self):
        arena()
        figure = scenes.make_box(size=(0.6, 0.6, 1.8), name="Figure", location=(0, 0, 0.9))
        self.check("arena_free", ground=GROUND, radius=4)
        figure.name = "Statue"
        self.check("arena_free", '"Statue" stands in the middle', {"Statue"}, ground=GROUND, radius=4)

    def test_closed(self):
        arena()
        self.check("arena_closed", ground=GROUND)
        scenes.reset()
        ground()
        self.check("arena_closed", "Walls and hills of 1.5 m stand on 0% of the way around, needs 50%", {GROUND}, ground=GROUND)
        scenes.reset()
        # A hill does it as well as a wall.
        ground(lambda x, y: 3 if max(abs(x), abs(y)) > 7.5 and y > -5 else 0)
        self.check("arena_closed", ground=GROUND)

    def test_way(self):
        wall, beam, _post = arena()
        rule = {"ground": GROUND, "width": 1.5, "height": 2}
        self.check("arena_way", **rule)
        # The front is shut, so only the gate is left. It is 3 m wide between its posts.
        front = piece("Front", (12, 0.5, 2), (-6, -6.5, 0))
        self.check("arena_way", **rule)
        for x in (-6, 6.5):
            copy(wall, (x, -6, 0), 90)
        beam.location.z = 1.5
        self.check("arena_way", "The way in is too low. The fighter needs 2 m over his feet", {GROUND}, **rule)
        beam.location.z = 2
        plug = piece("Plug", (2, 0.5, 2), (-1.5, 6, 0))
        self.check("arena_way", "The way in is too narrow. It must be 1.5 m wide all along", {GROUND}, **rule)
        plug.data.transform(Matrix.Diagonal((1.5, 1, 1, 1)))
        self.check("arena_way", "No way leads from the edge of the ground to the middle. Walls, stones or steep hills are in the way", {GROUND}, **rule)
        bpy.data.objects.remove(front)

    def test_way_over_slopes_and_stones(self):
        rule = {"ground": GROUND, "width": 1.5, "height": 2}
        # A ramp leads up to a middle that lies 2 m high, and all other sides are steep.
        ground(lambda x, y: 2 * max(0, min(1, (y + 10) / 5)) if abs(x) < 2.5 and y < 0 else 2 * (max(abs(x), abs(y)) < 7.5))
        self.check("arena_way", **rule)
        scenes.reset()
        ground(lambda x, y: 2 * (max(abs(x), abs(y)) < 7.5))
        self.check("arena_way", "No way leads from the edge of the ground to the middle. Walls, stones or steep hills are in the way", {GROUND}, **rule)
        scenes.reset()
        ground()
        stones(around(60, 7), size=1.2)
        self.check("arena_way", "No way leads from the edge of the ground to the middle. Walls, stones or steep hills are in the way", {GROUND}, **rule)

    def test_material(self):
        wall, beam, post = arena()
        rule = {"collection": RUINS}
        palette = picture()
        for obj in (wall, beam, post):
            obj.data.materials.append(palette)
        self.check("arena_material", **rule)
        bent = rope()
        self.check("arena_material", '"Rope" does not have the material "Palette" yet', {"Rope"}, **rule)
        bent.data.materials.append(palette)
        self.check("arena_material", **rule)
        beam.data.materials[0] = picture("Other")
        ok, detail, place = checker.check_now(bpy.context, {"rule": "arena_material", **rule})
        self.assertFalse(ok)
        self.assertTrue(detail and place.objects)

    def test_rubble(self):
        ground()
        rule = {"ground": GROUND, "other": "Stone", "at_least": 10, "at_most": 30}
        tree = stones(around(20))
        self.check("arena_rubble", **rule)
        # One in ten may be wrong.
        points = bpy.data.objects["Points"].data
        for number, height in ((0, 1), (1, -1)):
            points.vertices[number].co.z = height
        self.check("arena_rubble", **rule)
        for vert in points.vertices:
            vert.co.z = 1
        self.check("arena_rubble", "20 of 20 stones hang over the ground", {GROUND}, **rule)
        for vert in points.vertices:
            vert.co.z = -1
        self.check("arena_rubble", "20 of 20 stones are under the ground", {GROUND}, **rule)
        self.check("arena_rubble", 'There are 20 copies on "Ground", needs 21 to 30', **{**rule, "at_least": 21})
        del tree

    def test_scale(self):
        wall, _beam, post = arena()
        rule = {"collection": RUINS, "names": [GROUND]}
        self.check("arena_scale", **rule)
        post.scale.z = 1.5
        self.check("arena_scale", '"Post" has the scale (1, 1, 1.5), needs 1 along each axis', {"Post"}, **rule)
        bpy.data.objects[GROUND].scale = (2, 2, 1)
        self.check("arena_scale", '"Post" and 1 more have a scale of their own. The first has (1, 1, 1.5)', {"Post", GROUND}, **rule)
        del wall

    def test_triangles(self):
        self.check("arena_triangles", "There is nothing in the scene yet", at_most=100)
        arena()
        # 800 for the ground and 12 for each of the 17 boxes.
        self.check("arena_triangles", at_most=1004)
        self.check("arena_triangles", 'The scene has 1004 triangles, needs 1003 or fewer. "Ground" alone has 800', {GROUND}, at_most=1003)
        # The fighter does not count, a rope counts once, and each stone counts.
        scenes.make_box(name="Figure")
        self.check("arena_triangles", at_most=1004)
        bent = rope()
        shown = bent.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        tube = sum(len(face.vertices) - 2 for face in shown.polygons)
        self.check("arena_triangles", at_most=1004 + tube)
        stones(around(20))
        # The model of the stone counts too, and so does each copy.
        self.check("arena_triangles", at_most=1004 + tube + 21 * 12)
        self.check("arena_triangles", f'The scene has {1004 + tube + 252} triangles, needs {1003 + tube + 252} or fewer. "Ground" alone has 1040', {GROUND}, at_most=1003 + tube + 252)

    def test_a_huge_sculpt_is_fast(self):
        """What has more faces than MOST counts as its box, so its points are not read one by one."""
        arena()
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1200, y_segments=1200, size=0.5)
        scenes._placed(bm, "Sculpt", (1, 1, 1))
        bpy.context.view_layer.update()
        start = time.perf_counter()
        self.check("arena_free", '"Sculpt" stands in the middle', {"Sculpt"}, modes=("OBJECT",), ground=GROUND, radius=4)
        self.assertLess(time.perf_counter() - start, 1.5)

    def test_fbx(self):
        arena()
        rope()
        rule = {"file": "arena.fbx", "collection": RUINS, "names": [GROUND]}
        modes = ("OBJECT",)
        self.assertFalse(checker.check_now(bpy.context, {"rule": "arena_fbx", **rule})[0])
        with tempfile.TemporaryDirectory(prefix="blearn-") as folder:
            path = Path(folder)

            def export(names, **options):
                (path / "arena.fbx").unlink(missing_ok=True)
                bpy.ops.wm.save_as_mainfile(filepath=str(path / "arena.blend"))
                for obj in bpy.context.scene.objects:
                    obj.select_set(obj.name in names)
                bpy.ops.export_scene.fbx(filepath=str(path / "arena.fbx"), use_selection=True, apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, **options)

            every = [obj.name for obj in bpy.context.scene.objects]
            export(every)
            self.check("arena_fbx", modes=modes, **rule)
            beam = bpy.data.objects["Beam"]
            beam.location.x += 0.5
            self.check("arena_fbx", '"Beam" was moved after the export. Export "arena.fbx" again', shows=["Beam"], modes=modes, **rule)
            export(every, global_scale=2)
            self.check("arena_fbx", modes=modes, **rule)
            export([name for name in every if name != "Beam"])
            self.check("arena_fbx", '"Beam" is not in "arena.fbx"', modes=modes, **rule)
            export([GROUND])
            self.check("arena_fbx", '"Wall" and 17 more are not in "arena.fbx"', modes=modes, **rule)
            stones(around(20))
            export(every)
            self.check("arena_fbx", '"Ground" has 800 triangles in "arena.fbx", and shows 1040 here', modes=modes, **rule)
            bpy.ops.wm.read_factory_settings(use_empty=True)


if __name__ == "__main__":
    unittest.main()
