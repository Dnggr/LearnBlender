"""Tests of the rules about several materials on one object: material_slots, material_slots_used and material_look."""

import unittest

import bmesh
import bpy
from mathutils import Matrix

import scenes
from blearn import checker, rules

OK = (True, "")
TOOL = "Hammer"
BROWN = (0.254, 0.102, 0.024, 1)
GRAY = (0.112, 0.125, 0.141, 1)
GREEN = (0.05, 0.147, 0.078, 1)
# Where the middle of each part lies in the box around the tool, from 0 to 1.
HEAD, HANDLE, RING = [0.5, 0.5, 0.9], [0.5, 0.5, 0.5], [0.5, 0.5, 0.05]
BOXES = {"head": ((-0.5, -0.2, 1.6), (0.5, 0.2, 2.0)), "handle": ((-0.05, -0.05, 0.1), (0.05, 0.05, 1.9)), "ring": ((-0.1, -0.1, 0), (0.1, 0.1, 0.2))}


def make_material(name, color, metallic=0.0):
    material = bpy.data.materials.new(name)
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Metallic"].default_value = metallic
    return material


def make_tool():
    """A head, a handle and a ring: three boxes in one mesh that share no corner. Six faces each, in this order."""
    corners, faces = [], []
    for low, high in BOXES.values():
        start = len(corners)
        corners += [(x, y, z) for z in (low[2], high[2]) for x, y in ((low[0], low[1]), (high[0], low[1]), (high[0], high[1]), (low[0], high[1]))]
        sides = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        faces += [tuple(start + corner for corner in side) for side in sides]
    mesh = bpy.data.meshes.new(TOOL)
    mesh.from_pydata(corners, [], faces)
    mesh.update()
    return scenes.add_object(TOOL, mesh)


class MaterialSlotTests(unittest.TestCase):
    """A hammer with a head and a ring of iron and a handle of wood."""

    def setUp(self):
        scenes.reset()
        self.obj = make_tool()
        self.iron, self.wood = make_material("Iron", GRAY, 1.0), make_material("Wood", BROWN)
        self.use([self.wood, self.iron], head=1, handle=0, ring=1)

    def use(self, materials, head, handle, ring):
        self.obj.data.materials.clear()
        for material in materials:
            self.obj.data.materials.append(material)
        for face in self.obj.data.polygons:
            face.material_index = (head, handle, ring)[face.index // 6]

    def slots(self, count=2):
        return rules.material_slots(bpy.context, TOOL, count=count)

    def used(self):
        return rules.material_slots_used(bpy.context, TOOL)

    def looks(self):
        return (
            rules.material_look(bpy.context, TOOL, part="head", at=HEAD, look="iron"),
            rules.material_look(bpy.context, TOOL, part="handle", at=HANDLE, look="wood"),
            rules.material_look(bpy.context, TOOL, part="ring", at=RING, look="iron"),
        )

    def assert_good(self):
        self.assertEqual((self.slots(), self.used(), *self.looks()), (OK,) * 5)

    def shader(self, material):
        return material.node_tree.nodes["Principled BSDF"]

    def test_good(self):
        self.assert_good()

    def test_at_least(self):
        def slots(count):
            return rules.material_slots(bpy.context, TOOL, count=count, or_more=True)

        self.assertEqual([slots(1), slots(2)], [OK, OK])
        self.assertEqual(slots(3), (False, f'"{TOOL}" has 2 material slots, needs at least 3'))
        self.obj.data.materials.append(None)
        self.assertEqual(slots(2), (False, "Slot 3 from the top is empty"))

    def test_one_material_in_several_slots_counts_once(self):
        self.use([self.iron, self.iron, self.iron, self.wood], head=1, handle=3, ring=2)
        told = (False, '"Iron" is in 3 slots, so "Hammer" has only 2 different materials, needs at least 4')
        self.assertEqual(rules.material_slots(bpy.context, TOOL, count=4, or_more=True), told)
        self.assertEqual(rules.material_slots(bpy.context, TOOL, count=2, or_more=True), OK)
        self.use([self.iron, self.iron], head=0, handle=1, ring=0)
        self.assertEqual(self.slots(), (False, '"Iron" is in 2 slots, so "Hammer" has only 1 different material, needs 2'))

    def test_order_and_names_do_not_matter(self):
        self.iron.name, self.wood.name = "Material.001", "Iron"
        self.use([self.iron, self.wood], head=0, handle=1, ring=0)
        self.assert_good()

    def test_moved_turned_and_resized(self):
        self.obj.matrix_world = Matrix.Translation((3, 1, 2)) @ Matrix.Rotation(1, 4, "X") @ Matrix.Diagonal((2, -1, 0.5, 1))
        self.assert_good()

    def test_applied_and_cut(self):
        self.obj.data.transform(Matrix.Translation((3, 1, 2)) @ Matrix.Diagonal((2, 1, 0.5, 1)))
        bm = bmesh.new()
        bm.from_mesh(self.obj.data)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=True)
        bm.to_mesh(self.obj.data)
        bm.free()
        self.assert_good()

    def test_turned_and_applied(self):
        # Only with the corners of the starter file can the rule tell the parts of a turned mesh apart.
        places = [list(vert.co) for vert in self.obj.data.vertices]
        parts = (("head", HEAD, "iron"), ("handle", HANDLE, "wood"), ("ring", RING, "iron"))
        for turn in (0.4, 1.5708, 3.14159):
            for axis in "XYZ":
                with self.subTest(turn=turn, axis=axis):
                    self.obj.data.transform(Matrix.Rotation(turn, 4, axis))
                    self.assertEqual([rules.material_look(bpy.context, TOOL, *part, places=places) for part in parts], [OK] * 3)
        self.use([self.wood, self.iron], head=0, handle=1, ring=1)
        self.assertEqual([rules.material_look(bpy.context, TOOL, *part, places=places)[0] for part in parts], [False, False, True])

    def test_see_through_wood(self):
        self.shader(self.wood).inputs["Alpha"].default_value = 0
        self.assertEqual(self.looks()[1], (False, 'The handle uses "Wood". Alpha is 0, so the material can\'t be seen. Set Alpha to 1'))

    def test_materials_on_the_object_instead_of_the_mesh(self):
        for number, material in enumerate((self.wood, self.iron)):
            self.obj.data.materials[number] = None
            self.obj.material_slots[number].link = "OBJECT"
            self.obj.material_slots[number].material = material
        self.assert_good()

    def test_edit_mode_reads_the_live_faces(self):
        bpy.context.view_layer.objects.active = self.obj
        bpy.ops.object.mode_set(mode="EDIT")
        for face in bmesh.from_edit_mesh(self.obj.data).faces:
            face.material_index = 0
        self.assertEqual(self.used(), (False, 'No face uses "Iron", in slot 2 from the top'))
        self.assertEqual(self.obj.mode, "EDIT")

    def test_no_slot(self):
        self.obj.data.materials.clear()
        nothing = (False, f'"{TOOL}" has no material slot yet')
        self.assertEqual((self.slots(), self.used()), (nothing,) * 2)
        self.assertEqual([found[1] for found in self.looks()], ["The head has no material", "The handle has no material", "The ring has no material"])

    def test_one_slot(self):
        self.use([self.iron], head=0, handle=0, ring=0)
        self.assertEqual(self.slots(), (False, f'"{TOOL}" has 1 material slot, needs 2'))
        self.assertEqual(self.used(), OK)
        self.assertEqual(self.looks(), (OK, (False, 'The handle uses "Iron", which is a metal: Metallic is 1, needs 0.1 or less'), OK))

    def test_empty_slot(self):
        self.use([self.wood, self.iron, None], head=1, handle=0, ring=1)
        self.assertEqual(self.slots(), (False, "Slot 3 from the top is empty"))
        self.assertEqual(self.used(), OK)
        self.use([self.wood, None], head=1, handle=0, ring=1)
        self.assertEqual(self.slots(), (False, "Slot 2 from the top is empty"))
        self.assertEqual(self.looks()[0], (False, "The head has no material"))

    def test_unused_third_slot(self):
        self.use([self.wood, self.iron, make_material("Paint", GREEN)], head=1, handle=0, ring=1)
        self.assertEqual(self.slots(), (False, f'"{TOOL}" has 3 material slots, needs 2'))
        self.assertEqual(self.used(), (False, 'No face uses "Paint", in slot 3 from the top'))

    def test_one_material_in_two_slots(self):
        self.use([self.wood, self.iron, self.iron], head=1, handle=0, ring=2)
        self.assertEqual((self.slots()[0], self.used(), *self.looks()), (False, OK, OK, OK, OK))

    def test_number_past_the_last_slot_shows_the_last(self):
        self.use([self.wood, self.iron], head=5, handle=0, ring=1)
        self.assert_good()

    def test_swapped(self):
        self.use([self.wood, self.iron], head=0, handle=1, ring=0)
        self.assertEqual((self.slots(), self.used()), (OK, OK))
        head, handle, ring = self.looks()
        self.assertEqual(head, (False, 'The head uses "Wood", which is not a metal: Metallic is 0, needs 0.9 or more'))
        self.assertEqual(handle, (False, 'The handle uses "Iron", which is a metal: Metallic is 1, needs 0.1 or less'))
        self.assertFalse(ring[0])

    def test_some_faces_of_a_part(self):
        self.obj.data.polygons[2].material_index = 0
        self.assertEqual(self.looks()[0], (False, 'Some faces of the head use "Wood", which is not a metal: Metallic is 0, needs 0.9 or more'))
        self.use([self.wood, self.iron, None], head=1, handle=0, ring=1)
        self.obj.data.polygons[2].material_index = 2
        self.assertEqual(self.looks()[0], (False, "Some faces of the head have no material"))

    def test_colors(self):
        for name, kind, part, message in (
            ("green", "wood", 1, 'The handle uses "Wood", which is not brown'),
            ("green", "iron", 0, 'The head uses "Iron", which is not gray'),
            ("gray", "wood", 1, 'The handle uses "Wood", which is not brown'),
            ("brown", "iron", 0, 'The head uses "Iron", which is not gray'),
        ):
            with self.subTest(name=name, part=part):
                self.setUp()
                shader = self.shader(getattr(self, kind))
                shader.inputs["Base Color"].default_value = {"green": GREEN, "gray": GRAY, "brown": BROWN}[name]
                self.assertEqual(self.looks()[part], (False, message))

    def test_browns_and_grays(self):
        for code in ("5A3417", "A86F3C", "8A5A2B", "8B4513", "D2B48C", "3B2A1E", "5C2E1F", "6B4A32"):
            with self.subTest(brown=code):
                self.shader(self.wood).inputs["Base Color"].default_value = linear(code)
                self.assertEqual(self.looks()[1], OK)
        for code in ("FF0000", "FFFF00", "7A7D82", "FFFFFF", "000000", "3F6B4F", "2244AA"):
            with self.subTest(not_brown=code):
                self.shader(self.wood).inputs["Base Color"].default_value = linear(code)
                self.assertFalse(self.looks()[1][0])
        for code in ("7A7D82", "5E6369", "E7E7E7", "3C3F45", "6B625A", "1A1A1A"):
            with self.subTest(gray=code):
                self.shader(self.iron).inputs["Base Color"].default_value = linear(code)
                self.assertEqual(self.looks()[0], OK)

    def test_materials_of_the_lesson_before(self):
        # Rusty iron and wood with a grain, both from a texture through a Color Ramp.
        add_ramp(self.iron, "ShaderNodeTexNoise", "3C3F45", "B5602D", 0.45, 0.55)
        add_ramp(self.wood, "ShaderNodeTexWave", "5A3417", "A86F3C")
        self.assert_good()
        add_ramp(self.wood, "ShaderNodeTexWave", "000000", "FFFFFF")
        self.assertEqual(self.looks()[1], (False, 'The handle uses "Wood", which is not brown'))

    def test_mixed_browns(self):
        nodes, links = self.wood.node_tree.nodes, self.wood.node_tree.links
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        colors = [socket for socket in mix.inputs if socket.enabled and socket.type == "RGBA"]
        colors[0].default_value, colors[1].default_value = linear("5A3417"), linear("A86F3C")
        links.new(nodes.new("ShaderNodeTexNoise").outputs["Factor"], next(s for s in mix.inputs if s.enabled and s.name == "Factor"))
        links.new(next(s for s in mix.outputs if s.enabled), self.shader(self.wood).inputs["Base Color"])
        self.assert_good()

    def test_plain_texture_is_not_brown_and_an_image_is_not_judged(self):
        nodes, links = self.wood.node_tree.nodes, self.wood.node_tree.links
        links.new(nodes.new("ShaderNodeTexNoise").outputs["Color"], self.shader(self.wood).inputs["Base Color"])
        self.assertEqual(self.looks()[1], (False, 'The handle uses "Wood", which is not brown'))
        links.new(nodes.new("ShaderNodeTexImage").outputs["Color"], self.shader(self.wood).inputs["Base Color"])
        self.assertEqual(self.looks()[1], OK)

    def test_other_shaders(self):
        # As in material_setting: a Diffuse BSDF is no metal, a Glossy BSDF is one.
        for material, kind, name in ((self.wood, "ShaderNodeBsdfDiffuse", BROWN), (self.iron, "ShaderNodeBsdfAnisotropic", GRAY)):
            nodes, links = material.node_tree.nodes, material.node_tree.links
            shader = nodes.new(kind)
            shader.inputs["Color"].default_value = name
            links.new(shader.outputs[0], nodes["Material Output"].inputs["Surface"])
        self.assert_good()
        self.use([self.iron, self.wood], head=1, handle=0, ring=0)
        head, handle, _ring = self.looks()
        self.assertEqual(head, (False, 'The head uses "Wood", which is not a metal: Metallic is 0, needs 0.9 or more'))
        self.assertEqual(handle, (False, 'The handle uses "Iron", which is a metal: Metallic is 1, needs 0.1 or less'))

    def test_nothing_on_the_surface(self):
        self.iron.node_tree.links.clear()
        self.assertEqual(self.looks()[0], (False, 'The head uses "Iron". No wire reaches Surface on the Material Output node, so the material is not used'))

    def test_wire_into_metallic(self):
        nodes, links = self.iron.node_tree.nodes, self.iron.node_tree.links
        links.new(nodes.new("ShaderNodeTexNoise").outputs["Factor"], self.shader(self.iron).inputs["Metallic"])
        self.assertEqual(self.looks()[0], (False, 'The head uses "Iron". A wire is connected to Metallic, so the number you set there is not used'))

    def test_viewport_display_is_not_the_material(self):
        plain = make_material("Wood", (0.8, 0.8, 0.8, 1))
        plain.diffuse_color = BROWN
        self.use([plain, self.iron], head=1, handle=0, ring=1)
        self.assertEqual(self.looks()[1], (False, 'The handle uses "Wood.001", which is not brown'))

    def test_part_that_is_not_there(self):
        scenes.delete_faces(self.obj, lambda face: face.index >= 12)
        self.assertEqual(self.looks()[2], (False, "The ring is not where it was in the starter file"))

    def test_checks_run_with_their_arguments(self):
        checks = [
            {"rule": "material_slots", "label": "a", "name": TOOL, "count": 2},
            {"rule": "material_slots_used", "label": "b", "name": TOOL},
            {"rule": "material_look", "label": "c", "name": TOOL, "part": "head", "at": HEAD, "look": "iron"},
        ]
        self.assertEqual([found["ok"] for found in checker.run_checks(bpy.context, {"checks": checks})], [True] * 3)


def linear(code):
    channels = [int(code[start : start + 2], 16) / 255 for start in (0, 2, 4)]
    return (*(value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in channels), 1)


def add_ramp(material, texture, first, second, start=0.0, end=1.0):
    nodes, links = material.node_tree.nodes, material.node_tree.links
    ramp = nodes.new("ShaderNodeValToRGB")
    for stop, code, place in zip(ramp.color_ramp.elements, (first, second), (start, end)):
        stop.color, stop.position = linear(code), place
    links.new(nodes.new(texture).outputs["Color"], ramp.inputs[0])
    links.new(ramp.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
