"""Tests of the rules about copies that Geometry Nodes scatter over a ground. The node trees are real ones."""

import math
import unittest

import bpy

import scenes
from blearn import checker


def mesh(name, verts, faces, at=(0, 0, 0), materials=()):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new(name, data)
    obj.location = at
    bpy.context.scene.collection.objects.link(obj)
    for material in materials:
        data.materials.append(bpy.data.materials.new(material))
    return obj


def yard():
    """4 x 4 m in squares of 0.5 m, a little hilly. The two columns in the middle have the material "Path"."""
    verts = [(x / 2 - 2, y / 2 - 2, 0.1 * math.sin(x + 2 * y)) for y in range(9) for x in range(9)]
    obj = mesh("Yard", verts, [(i, i + 1, i + 10, i + 9) for i in range(72) if i % 9 < 8], materials=("Lawn", "Path"))
    for face in obj.data.polygons:
        face.material_index = int(abs(face.center.x) < 0.5)
    obj.vertex_groups.new(name="Grass").add([vert.index for vert in obj.data.vertices if abs(vert.co.x) > 0.6], 1, "REPLACE")
    return obj


def tuft():
    """Two blades that lean out, joined at the root, which is the origin."""
    return mesh("Tuft", [(0, 0, -0.01), (0.1, 0, 0.3), (0.03, 0.06, 0.05), (-0.06, 0.04, 0.2), (-0.05, -0.03, 0.05)], [(0, 1, 2), (0, 3, 4)], at=(6, 1, 0.5))


class Nodes:
    """A node tree on an object: stones or tufts on points, with the ground. `change` can rewire it afterwards."""

    def __init__(self, obj, model, distance=0.6, group="Grass", turn=(0, 0, 6.28), sizes=(0.7, 1.3), ground=True):
        self.tree = bpy.data.node_groups.new("Scatter", "GeometryNodeTree")
        self.tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        self.tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        self.modifier = obj.modifiers.new("GeometryNodes", "NODES")
        self.modifier.node_group = self.tree
        self.first, self.last = self.add("NodeGroupInput"), self.add("NodeGroupOutput")
        self.spread = self.add("GeometryNodeDistributePointsOnFaces")
        self.spread.distribute_method = "POISSON"
        self.spread.inputs["Distance Min"].default_value = distance
        self.put, self.join, self.info = self.add("GeometryNodeInstanceOnPoints"), self.add("GeometryNodeJoinGeometry"), self.add("GeometryNodeObjectInfo")
        self.info.inputs["Object"].default_value = model
        self.wire(self.first, "Geometry", self.spread, "Mesh")
        self.wire(self.spread, "Points", self.put, "Points")
        self.wire(self.info, "Geometry", self.put, "Instance")
        self.wire(self.put, "Instances", self.join, "Geometry")
        self.wire(self.join, "Geometry", self.last, "Geometry")
        if ground:
            self.wire(self.first, "Geometry", self.join, "Geometry")
        if group:
            named = self.add("GeometryNodeInputNamedAttribute")
            named.inputs["Name"].default_value = group
            self.wire(named, "Attribute", self.spread, "Selection")
        if turn:
            node = self.random("FLOAT_VECTOR", (0, 0, 0), turn)
            self.wire(node, "Value", self.put, "Rotation")
        if sizes:
            self.wire(self.random("FLOAT", *sizes), "Value", self.put, "Scale")

    def add(self, kind):
        return self.tree.nodes.new(kind)

    def random(self, kind, low, high):
        node = self.add("FunctionNodeRandomValue")
        node.data_type = kind
        for name, value in (("Min", low), ("Max", high)):
            next(socket for socket in node.inputs if socket.enabled and socket.name == name).default_value = value
        return node

    def wire(self, start, output, end, into):
        out = next(socket for socket in start.outputs if socket.enabled and socket.name == output)
        self.tree.links.new(out, next(socket for socket in end.inputs if socket.enabled and socket.name == into))

    def between(self, kind, output="Geometry", into="Geometry", before=None):
        """A node on the wire in front of `before`, or of Group Output."""
        before = before or self.last
        node = self.add(kind)
        link = before.inputs[0].links[0]
        start, name = link.from_node, link.from_socket.name
        self.tree.links.remove(link)
        self.wire(start, name, node, into)
        self.wire(node, output, before, before.inputs[0].name)
        return node


class NodeRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.yard, self.tuft = yard(), tuft()

    def check(self, rule, **more):
        """The answer in Object Mode, which has to be the same in Edit Mode."""
        bpy.context.view_layer.update()
        obj = bpy.data.objects["Yard"]
        check = {"rule": rule, "name": "Yard", **more}
        passed, detail = checker.check_now(bpy.context, check)[:2]
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(checker.check_now(bpy.context, check)[:2], (passed, detail), "in Edit Mode")
        bpy.ops.object.mode_set(mode="OBJECT")
        return passed, detail

    def all(self, **changed):
        """The labels of the rules that fail."""
        rules = {
            "nodes_modifier": {},
            "scatter_ground": {},
            "scatter_count": {"other": "Tuft", "at_least": 10, "at_most": 60},
            "scatter_on_ground": {},
            "scatter_keeps_off": {"material": "Path"},
            "scatter_upright": {"other": "Tuft"},
            "scatter_triangles": {"at_most": 700},
        }
        failed = [rule for rule, more in rules.items() if not self.check(rule, **more)[0]]
        return failed + [what for what in ("turns", "sizes") if not self.check("scatter_varied", other="Tuft", what=what)[0]]

    def fails(self, words, rule, **more):
        passed, detail = self.check(rule, **more)
        self.assertFalse(passed)
        self.assertIn(words, detail)

    def test_a_good_scatter_passes_every_rule(self):
        Nodes(self.yard, self.tuft)
        self.assertEqual(self.all(), [])

    def test_other_ways_to_the_same_result_pass(self):
        nodes = Nodes(self.yard, self.tuft)
        nodes.between("GeometryNodeRealizeInstances")
        self.assertEqual(self.all(), [])
        bpy.context.view_layer.objects.active = self.yard
        bpy.ops.object.modifier_apply(modifier="GeometryNodes")
        self.assertEqual(self.all(), ["nodes_modifier"])

    def test_a_ground_that_was_moved_turned_and_scaled_passes(self):
        Nodes(self.yard, self.tuft)
        self.yard.location, self.yard.rotation_euler = (3, -2, 1), (0, 0, 0.7)
        self.assertEqual(self.all(), [])

    def test_a_collection_as_model_passes(self):
        nodes = Nodes(self.yard, self.tuft)
        group = bpy.data.collections.new("Plants")
        bpy.context.scene.collection.children.link(group)
        self.tuft.location = (0, 0, 0)
        group.objects.link(self.tuft)
        info = nodes.add("GeometryNodeCollectionInfo")
        info.inputs["Collection"].default_value = group
        nodes.wire(info, "Instances", nodes.put, "Instance")
        self.assertEqual(self.all(), [])

    def test_the_modifier_must_have_a_group_and_be_on(self):
        self.fails("has no Geometry Nodes modifier", "nodes_modifier")
        empty = self.yard.modifiers.new("GeometryNodes", "NODES")
        self.fails("has no node group yet", "nodes_modifier")
        self.yard.modifiers.remove(empty)
        Nodes(self.yard, self.tuft).modifier.show_viewport = False
        self.fails("switched off", "nodes_modifier")

    def test_the_ground_must_stay(self):
        Nodes(self.yard, self.tuft, ground=False)
        self.fails("is gone, and only", "scatter_ground")
        self.fails("is gone, so no copy stands on it", "scatter_on_ground")

    def test_the_ground_must_stay_when_only_points_or_real_mesh_are_left(self):
        nodes = Nodes(self.yard, self.tuft, ground=False)
        nodes.between("GeometryNodeRealizeInstances")
        self.fails("is gone, and only", "scatter_ground")
        nodes.wire(nodes.spread, "Points", nodes.last, "Geometry")
        self.fails("points are left", "scatter_ground")
        self.fails("no model stands on them", "scatter_count", other="Tuft", at_least=1, at_most=99)

    def test_copies_are_counted(self):
        self.fails('There is no copy on "Yard"', "scatter_count", other="Tuft", at_least=10, at_most=60)
        Nodes(self.yard, self.tuft)
        self.fails("needs 100 to 200", "scatter_count", other="Tuft", at_least=100, at_most=200)

    def test_copies_of_another_model_do_not_count(self):
        cube = scenes.make_box(size=(0.1, 0.1, 0.1), name="Crate")
        Nodes(self.yard, cube)
        self.fails('not a copy of "Tuft"', "scatter_count", other="Tuft", at_least=1, at_most=99)

    def test_copies_must_touch_the_ground(self):
        nodes = Nodes(self.yard, self.tuft)
        lift = nodes.between("GeometryNodeTranslateInstances", "Instances", "Instances", before=nodes.join)
        # The first wire of Join Geometry can be that of the ground, so both are set anew.
        for link in list(nodes.join.inputs[0].links):
            nodes.tree.links.remove(link)
        nodes.wire(nodes.put, "Instances", lift, "Instances")
        nodes.wire(lift, "Instances", nodes.join, "Geometry")
        nodes.wire(nodes.first, "Geometry", nodes.join, "Geometry")
        for height, words in ((0.2, "over the ground"), (-0.4, "sunk into the ground"), (0, None)):
            lift.inputs["Translation"].default_value = (0, 0, height)
            self.assertEqual(self.check("scatter_on_ground")[0], words is None)
            if words:
                self.fails(words, "scatter_on_ground")

    def test_relative_copies_stand_beside_the_ground(self):
        Nodes(self.yard, self.tuft).info.transform_space = "RELATIVE"
        self.fails("beside the ground", "scatter_on_ground")

    def test_copies_must_keep_off_a_part(self):
        Nodes(self.yard, self.tuft, group=None)
        self.fails('with the material "Path"', "scatter_keeps_off", material="Path")
        self.fails('No part of the ground has the material "Mud"', "scatter_keeps_off", material="Mud")
        place = checker.check_now(bpy.context, {"rule": "scatter_keeps_off", "name": "Yard", "material": "Path"})[2]
        self.assertEqual((place.kind, place.objects[0]), ("FACE", "Yard"))
        self.assertEqual({self.yard.data.polygons[number].material_index for number in place.parts}, {1})

    def test_plants_must_stand_upright(self):
        Nodes(self.yard, self.tuft, turn=(6.28, 6.28, 6.28))
        self.fails("upside down", "scatter_upright", other="Tuft")

    def test_copies_must_differ(self):
        Nodes(self.yard, self.tuft, turn=None, sizes=None)
        self.fails("turned the same way", "scatter_varied", other="Tuft", what="turns")
        self.fails("have the same size", "scatter_varied", other="Tuft", what="sizes")

    def test_a_small_difference_is_not_enough(self):
        Nodes(self.yard, self.tuft, turn=(0, 0, 0.6), sizes=(1, 1.1))
        self.fails("almost the same way", "scatter_varied", other="Tuft", what="turns")
        self.fails("almost the same size", "scatter_varied", other="Tuft", what="sizes")

    def test_a_smallest_size_of_nothing_makes_specks(self):
        Nodes(self.yard, self.tuft, sizes=(0, 1))
        self.fails("so small that nobody sees", "scatter_varied", other="Tuft", what="sizes")

    def test_a_wide_range_of_sizes_is_fine(self):
        Nodes(self.yard, self.tuft, sizes=(0.3, 1.8))
        self.assertTrue(self.check("scatter_varied", other="Tuft", what="sizes")[0])

    def test_triangles_count_the_copies_too(self):
        Nodes(self.yard, self.tuft)
        self.assertTrue(self.check("scatter_triangles", at_most=300)[0])
        self.fails("needs at most 129", "scatter_triangles", at_most=129)

    def test_a_yard_that_is_missing_or_hidden_is_said(self):
        Nodes(self.yard, self.tuft)
        self.yard.name = "Garden"
        for rule in ("nodes_modifier", "scatter_ground", "scatter_on_ground"):
            passed, detail = checker.check_now(bpy.context, {"rule": rule, "name": "Yard"})[:2]
            self.assertFalse(passed)
            self.assertIn("Yard", detail)

    def test_far_too_many_copies_do_not_hold_blender_up(self):
        nodes = Nodes(self.yard, self.tuft)
        nodes.spread.distribute_method = "RANDOM"
        nodes.spread.inputs["Density"].default_value = 2000
        passed, detail = self.check("scatter_count", other="Tuft", at_least=10, at_most=60)
        self.assertFalse(passed)
        self.assertIn("needs 10 to 60", detail)


if __name__ == "__main__":
    unittest.main()
