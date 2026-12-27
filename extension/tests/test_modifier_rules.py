"""Tests of the rules about models that a modifier makes of a simpler one."""

import math
import tempfile
import unittest
from pathlib import Path

import bmesh
import bpy
import scenes
from blearn import checker
from mathutils import Matrix, Vector

RADIUS = 0.08
LINES = [[[0, 0, 0], [0, 0, 1]], [[1, 0, 0], [1, 0, 1]]]
SHEET = '"Bracer" is still a thin sheet without a thickness'
TWO = '"Bracer" has two walls, one on top of the other'


def tube(name="Bracer", sides=12, radius=0.1, at=(0, 0, 0), share=1.0, ends=False):
    """A ring of faces around the Z axis, from 0.2 to 0.8. With a smaller `share` it goes only part of the way."""
    bm = bmesh.new()
    count = round(sides * share)
    rings = [[bm.verts.new((radius * math.cos(k * math.tau / sides), radius * math.sin(k * math.tau / sides), z)) for k in range(count if share == 1 else count + 1)] for z in (0.2, 0.8)]
    for k in range(count):
        after = (k + 1) % sides if share == 1 else k + 1
        bm.faces.new((rings[0][k], rings[0][after], rings[1][after], rings[1][k]))
    if ends:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[1])
    return scenes._placed(bm, name, at)


def solidify(obj, thickness=0.02, offset=1.0, even=True):
    modifier = obj.modifiers.new("Solidify", "SOLIDIFY")
    modifier.thickness, modifier.offset, modifier.use_even_offset = thickness, offset, even
    return modifier


def apply(obj):
    bpy.context.view_layer.update()
    obj.data = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    obj.modifiers.clear()


class ModifierRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.obj = tube()
        self.wall = solidify(self.obj)

    def check(self, rule, detail="", **options):
        bpy.context.view_layer.update()
        [result] = checker.run_checks(bpy.context, {"checks": [{"rule": rule, "label": "", "hint": "Do this.", "name": "Bracer", **options}]})
        self.assertEqual((result["ok"], result["detail"][: len(detail)] if detail else result["detail"]), (not detail, detail))

    def thick(self, detail=""):
        self.check("wall_thick", detail, low=0.01, high=0.03)

    def even(self, detail=""):
        self.check("wall_even", detail, high=0.03)

    def single(self, detail=""):
        self.check("wall_single", detail, high=0.03)

    def outside(self, detail=""):
        self.check("wall_outside", detail, other="Arm")

    def around(self, detail=""):
        self.check("wall_around", detail, other="Arm", part="a forearm", lines=LINES)

    def use(self, obj, *modifier, **settings):
        """Another model with the name Bracer."""
        bpy.data.objects.remove(self.obj)
        self.obj, obj.name = obj, "Bracer"
        return solidify(obj, *modifier, **settings)

    # wall_thick

    def test_a_wall_passes_with_the_modifier_applied_and_in_edit_mode(self):
        self.thick()
        bpy.context.view_layer.objects.active = self.obj
        bpy.ops.object.mode_set(mode="EDIT")
        self.thick()
        bpy.ops.object.mode_set(mode="OBJECT")
        apply(self.obj)
        self.thick()

    def test_the_thickness_is_measured_in_the_world(self):
        self.wall.thickness = 0.05
        self.thick('The wall of "Bracer" is 5 cm thick, needs 1 cm to 3 cm')
        self.wall.thickness = 0.005
        self.thick('The wall of "Bracer" is 0.5 cm thick, needs 1 cm to 3 cm')
        self.obj.scale = [3] * 3
        self.thick()
        self.obj.scale = [10] * 3
        self.thick('The wall of "Bracer" is 5 cm thick, needs 1 cm to 3 cm. It has a scale of its own')

    def test_a_sheet_and_a_wall_with_only_its_rim_have_no_thickness(self):
        self.wall.use_rim_only = True
        self.thick(SHEET)
        self.obj.modifiers.clear()
        self.thick(SHEET)
        self.even(SHEET)
        self.single(SHEET)

    def test_a_wall_without_a_rim_still_has_a_thickness(self):
        self.wall.use_rim = False
        self.thick()
        self.even()

    def test_a_solid_block_is_too_thick(self):
        self.use(tube("Solid", ends=True)).show_viewport = False
        self.thick('The wall of "Bracer" is 19.3 cm thick')

    def test_a_wall_that_is_inside_out_is_still_measured(self):
        apply(self.obj)
        self.obj.data.flip_normals()
        self.thick()
        self.even()

    def test_a_missing_model_and_one_without_faces_get_words(self):
        self.obj.name = "Cube"
        self.thick('No object named "Bracer"')
        self.obj.name = "Bracer"
        self.obj.data.clear_geometry()
        for run in (self.thick, self.even, self.single, self.outside):
            run('"Bracer" has no faces')

    # wall_even

    def test_a_sharp_corner_needs_even_thickness(self):
        self.use(tube("Square", sides=4), even=False)
        self.even()
        self.use(corner(), even=False)
        self.even('The wall of "Bracer" is ')
        self.obj.modifiers["Solidify"].use_even_offset = True
        self.even()

    # wall_single

    def test_two_walls_are_found(self):
        self.single()
        solidify(self.obj, 0.01)
        self.single(TWO)

    def test_two_walls_in_one_place_are_found(self):
        apply(self.obj)
        twice = bmesh.new()
        twice.from_mesh(self.obj.data)
        twice.from_mesh(self.obj.data)
        twice.to_mesh(self.obj.data)
        twice.free()
        self.single(TWO)

    # wall_outside

    def test_the_wall_must_lie_on_the_other_model(self):
        self.outside('No object named "Arm"')
        tube("Arm", radius=0.0999, ends=True)
        self.outside()
        self.wall.offset = -1
        self.outside('The wall of "Bracer" goes 2 cm into "Arm"')

    # wall_around

    def test_it_goes_around_either_side(self):
        self.around('No object named "Arm"')
        tube("Arm", radius=RADIUS, ends=True)
        self.around()
        self.obj.location.x = 1
        self.around()
        self.obj.location.x = 0.5
        self.around('"Bracer" is not around a forearm of "Arm"')

    def test_half_of_the_way_is_not_around(self):
        tube("Arm", radius=RADIUS, ends=True)
        self.use(tube("Half", share=0.5))
        self.around('"Bracer" goes around only 5')

    def test_it_moves_with_the_other_model(self):
        tube("Arm", radius=RADIUS, ends=True)
        for obj in (bpy.data.objects["Arm"], self.obj):
            obj.matrix_world = Matrix.Translation(Vector((3, 0, 0))) @ Matrix.Rotation(1, 4, "X")
        self.around()


def corner():
    """Three square sheets that meet in one point, as at the shoulder."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=0.2)
    bm.faces.ensure_lookup_table()
    away = [face for face in bm.faces if face.normal.x + face.normal.y + face.normal.z < 0]
    bmesh.ops.delete(bm, geom=away, context="FACES")
    return scenes._placed(bm, "Corner", (0, 0, 0))


def block(cuts=7, tall=3.0, wide=0.8):
    """A tall block from the floor up, with loops at even heights."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=wide / 2)
    faces = list(bm.faces)
    for _ in range(cuts + 1):
        made = bmesh.ops.extrude_face_region(bm, geom=faces)["geom"]
        faces = [part for part in made if isinstance(part, bmesh.types.BMFace)]
        bmesh.ops.translate(bm, vec=(0, 0, tall / (cuts + 1)), verts=[part for part in made if isinstance(part, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return scenes._placed(bm, "Tower", (0, 0, 0))


class LatticeRuleTests(unittest.TestCase):
    """A block of 3 m in a lattice of 4 rows, with the second row moved."""

    def setUp(self):
        scenes.reset()
        self.build()

    def build(self, move=0.6, **own):
        for obj in [obj for obj in bpy.data.objects if obj.type in ("MESH", "LATTICE")]:
            bpy.data.objects.remove(obj)
        self.obj = block(**own)
        self.cage = bpy.data.objects.new("Lattice", bpy.data.lattices.new("Lattice"))
        bpy.context.scene.collection.objects.link(self.cage)
        self.cage.data.points_w = 4
        self.cage.scale, self.cage.location = (1, 1, 3), (0, 0, 1.5)
        self.modifier = self.obj.modifiers.new("Lattice", "LATTICE")
        self.modifier.object = self.cage
        self.shift(1, move)

    def shift(self, row, x=0.0, z=0.0):
        for point in list(self.cage.data.points)[4 * row : 4 * row + 4]:
            point.co_deform += Vector((x, 0, z / 3))
        self.cage.data.update_tag()

    def edit(self, obj):
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        self.addCleanup(bpy.ops.object.mode_set, mode="OBJECT")

    def check(self, rule, detail="", **options):
        bpy.context.view_layer.update()
        [result] = checker.run_checks(bpy.context, {"checks": [{"rule": rule, "label": "", "hint": "Do this.", "name": "Tower", **options}]})
        self.assertEqual((result["ok"], result["detail"][: len(detail)] if detail else result["detail"]), (not detail, detail))

    def test_a_bent_model_passes(self):
        for rule in ("lattice_bound", "lattice_fits", "model_bent", "bend_soft", "foot_flat"):
            with self.subTest(rule):
                self.check(rule)
        self.check("loops_for_bend", parts=5)

    def test_bound(self):
        self.modifier.strength = 0.2
        self.check("lattice_bound", "Strength of the Lattice modifier is 0.20")
        self.modifier.strength, self.modifier.show_viewport = 1, False
        self.check("lattice_bound", 'The Lattice modifier of "Tower" is turned off')
        self.modifier.object = None
        self.check("lattice_bound", 'The Lattice modifier of "Tower" has no lattice yet')
        self.obj.modifiers.clear()
        self.check("lattice_bound", '"Tower" has no Lattice modifier')
        self.check("lattice_fits", '"Tower" has no Lattice modifier')

    def test_fits(self):
        self.cage.location.z = 2
        self.check("lattice_fits", '"Tower" sticks out of the lattice by 50 cm at the bottom')
        self.cage.location.z, self.cage.location.x = 1.5, 0.4
        self.check("lattice_fits", '"Tower" sticks out of the lattice by 30 cm at the left side')
        self.cage.location.x, self.cage.scale.z = 0, 7
        self.check("lattice_fits", "The lattice is more than 2 times as large")

    def test_fits_in_edit_mode_of_the_lattice(self):
        self.edit(self.cage)
        self.check("lattice_fits")
        self.cage.location.z = 2
        self.check("lattice_fits", '"Tower" sticks out of the lattice by 50 cm at the bottom')

    def test_loops(self):
        self.build(cuts=2)
        self.check("loops_for_bend", 'Some faces of "Tower" are', parts=5)

    def test_bent(self):
        self.build(move=0)
        self.check("model_bent", '"Tower" is still straight')
        for row in range(4):
            self.shift(row, row * 0.4)
        self.check("model_bent", '"Tower" leans, but it is still straight')

    def test_bent_in_edit_mode_of_the_model(self):
        self.edit(self.obj)
        self.check("model_bent", 'In its Edit Mode "Tower" is shown without the bend')

    def test_soft(self):
        self.build(move=2.5)
        self.shift(2, -2.5)
        self.check("bend_soft", '"Tower" has a sharp kink')

    def test_squashed(self):
        self.build(move=0, cuts=15)
        self.cage.data.points_w = 9
        self.cage.data.interpolation_type_w = "KEY_LINEAR"
        for row in (3, 4, 5):
            for point in list(self.cage.data.points)[4 * row : 4 * row + 4]:
                point.co_deform.xy *= 0
        self.cage.data.update_tag()
        self.check("bend_soft", 'A part of "Tower" is squashed')

    def test_foot(self):
        self.shift(0, z=0.5)
        self.check("foot_flat", '"Tower" floats')
        self.shift(0, z=-1.0)
        self.check("foot_flat", '"Tower" is in the ground')

    def test_a_flat_model_is_no_error(self):
        for vert in self.obj.data.vertices:
            vert.co.z = 0
        self.modifier.object = None
        self.check("model_bent", '"Tower" is flat')
        self.check("foot_flat", '"Tower" is flat')


class Limb(unittest.TestCase):
    """A horn that a Taper and a Bend make of a cylinder."""

    def setUp(self):
        self.build()

    def build(self, sides=8, tall=1.2, cuts=11, taper=-0.8, bend=100):
        scenes.reset()
        bm = bmesh.new()
        rings = [[bm.verts.new((0.15 * math.cos(k * math.tau / sides), 0.15 * math.sin(k * math.tau / sides), tall * level / (cuts + 1))) for k in range(sides)] for level in range(cuts + 2)]
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
        for below, above in zip(rings, rings[1:]):
            for k in range(sides):
                bm.faces.new((below[k], below[(k + 1) % sides], above[(k + 1) % sides], above[k]))
        self.obj = scenes._placed(bm, "Horn", (0, 0, 0))
        for method, axis, amount in (("TAPER", "Z", taper), ("BEND", "Y", math.radians(bend))):
            if amount:
                modifier = self.obj.modifiers.new("SimpleDeform", "SIMPLE_DEFORM")
                modifier.deform_method, modifier.deform_axis = method, axis
                setattr(modifier, "angle" if method == "BEND" else "factor", amount)

    def check(self, rule, start="", **more):
        bpy.context.view_layer.update()
        ok, detail = checker._run_check(bpy.context, {"rule": rule, "label": "", "hint": "", "name": "Horn", **more})
        self.assertEqual(ok, not start, detail)
        self.assertTrue(detail.startswith(start), detail)

    def test_good(self):
        for change in (lambda: None, lambda: setattr(self.obj, "location", (3, 0, 0)), lambda: self.build(bend=60), lambda: self.build(bend=170, tall=2, cuts=20), lambda: self.build(sides=4)):
            change()
            self.check("limb_slim")
            self.check("limb_smooth")
            self.check("limb_tapers")
            self.check("limb_bends", low=45, high=200)

    def test_the_bend_is_measured(self):
        for bend in (30, 60, 100, 150, 180):
            self.build(bend=bend, tall=2, cuts=19)
            self.check("limb_bends", low=bend - 8, high=bend + 8)

    def test_bad(self):
        self.check("limb_slim", '"Horn" is only', times=6)
        self.build(bend=0)
        self.check("limb_bends", '"Horn" is still straight', low=45, high=200)
        self.build(taper=0)
        self.check("limb_tapers", "The tip of")
        self.build(taper=0.8, bend=0)
        self.check("limb_tapers", '"Horn" gets thicker')
        self.build(cuts=1, bend=0)
        self.check("limb_smooth", 'A part of "Horn" is 50%')
        self.build(bend=250, tall=2)
        self.check("limb_bends", '"Horn" bends by', low=45, high=200)

    def test_odd_meshes_are_no_error(self):
        for vert in self.obj.data.vertices:
            vert.co.z = 0
        self.obj.modifiers.clear()
        for rule, more in (("limb_slim", {}), ("limb_smooth", {}), ("limb_tapers", {}), ("limb_bends", {"low": 45, "high": 200})):
            self.check(rule, '"Horn" is flat', **more)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((3, 0, 3)))
        bm.to_mesh(self.obj.data)
        self.obj.data.update()
        self.check("limb_slim", '"Horn" has parts that are not joined')
        self.obj.data.clear_geometry()
        for rule in ("limb_slim", "limb_smooth", "limb_tapers"):
            self.assertFalse(checker._run_check(bpy.context, {"rule": rule, "label": "", "hint": "", "name": "Horn"})[0])


class RockAndCageTests(unittest.TestCase):
    """The rules about a rough stone and the cage around it."""

    def build(self, strength=0.15, levels=2, thickness=0.04, stone=0.3, cage=0.5, shape=None, replace=True):
        scenes.reset()
        for name, radius in (("Stone", stone), ("Cage", cage)):
            bm = bmesh.new()
            if shape and name == "Cage":
                shape(bm)
            else:
                bmesh.ops.create_icosphere(bm, subdivisions=1, radius=radius)
            scenes._placed(bm, name, (0, 0, 0))
        self.stone, self.cage = bpy.data.objects["Stone"], bpy.data.objects["Cage"]
        if levels:
            fine = self.stone.modifiers.new("Subdivision", "SUBSURF")
            fine.subdivision_type, fine.levels = "SIMPLE", levels
        push = self.stone.modifiers.new("Displace", "DISPLACE")
        push.texture, push.strength = bpy.data.textures.new("Texture", "CLOUDS"), strength
        push.texture.noise_scale = 0.2
        if thickness:
            wire = self.cage.modifiers.new("Wireframe", "WIREFRAME")
            wire.thickness, wire.use_replace = thickness, replace

    def check(self, rule, start=""):
        more = {"rock_rough": {"name": "Stone"}, "cage_open": {"name": "Cage"}, "cage_bars": {"name": "Cage", "low": 0.006, "high": 0.08}, "cage_holds": {"name": "Stone", "other": "Cage"}}[rule]
        bpy.context.view_layer.update()
        ok, detail = checker._run_check(bpy.context, {"rule": rule, "label": "", "hint": "", **more})
        self.assertEqual(ok, not start, detail)
        self.assertTrue(detail.startswith(start), detail)

    def all_good(self):
        for rule in ("rock_rough", "cage_open", "cage_bars", "cage_holds"):
            self.check(rule)

    def test_good(self):
        self.build()
        self.all_good()
        for obj in (self.stone, self.cage):
            obj.location = (4, -2, 1)
            obj.scale = (-1, 1, 1)
        self.all_good()
        apply(self.stone)
        apply(self.cage)
        self.all_good()

    def test_stone(self):
        self.build(strength=0)
        self.check("rock_rough", '"Stone" is smooth')
        self.build(levels=0)
        self.check("rock_rough", '"Stone" has only 20 triangles')
        self.build(strength=0.04)
        self.check("rock_rough", '"Stone" is')
        for vert in self.stone.data.vertices:
            vert.co.z = 0
        self.stone.modifiers.remove(self.stone.modifiers["Displace"])
        self.check("rock_rough", '"Stone" is flat')

    def test_cage(self):
        self.build(thickness=0)
        self.check("cage_open", '"Cage" is closed on all sides')
        self.check("cage_bars", '"Cage" has no bars yet')
        self.build(replace=False)
        self.check("cage_open", '"Cage" is closed on all sides')
        self.check("cage_bars", '"Cage" has no bars yet')
        self.build(thickness=0.005)
        self.check("cage_bars", 'The bars of "Cage" are too thin')
        self.build(thickness=0.2, cage=1)
        self.check("cage_bars", 'The bars of "Cage" are too thick')
        self.build(thickness=0.2)
        self.check("cage_open", "Only ")

    def test_stone_in_cage(self):
        for x, start in ((0.3, '"Stone" sticks out of "Cage"'), (2, '"Stone" is outside of "Cage"')):
            self.build()
            self.stone.location.x = x
            self.check("cage_holds", start)
        self.build(thickness=0.3)
        self.check("cage_holds", '"Stone" touches the bars of "Cage"')
        self.build(shape=lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.5, radius2=0.5, depth=1))
        self.check("cage_holds", '"Stone" can fall out of "Cage": a gap at the ')
        self.build(stone=0.1, strength=0.03)
        self.check("cage_holds", '"Stone" can fall out of "Cage"')

    def test_edit_mode(self):
        self.build()
        bpy.context.view_layer.objects.active = self.cage
        bpy.ops.object.mode_set(mode="EDIT")
        for rule in ("cage_open", "cage_bars", "cage_holds"):
            self.check(rule, 'In its Edit Mode "Cage" is shown without Wireframe')
        self.cage.modifiers["Wireframe"].show_in_editmode = True
        self.all_good()
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.context.view_layer.objects.active = self.stone
        bpy.ops.object.mode_set(mode="EDIT")
        self.check("rock_rough", 'In its Edit Mode "Stone" is shown without Displace')

    def test_odd_meshes_are_no_error(self):
        rules = ("rock_rough", "cage_open", "cage_bars", "cage_holds")
        self.build()
        for obj in (self.stone, self.cage):
            obj.modifiers.clear()
            for vert in obj.data.vertices:
                vert.co.z = 0
            obj.data.update()
        for rule in rules:
            self.check(rule, '"')
        self.build()
        for obj in (self.cage, self.stone):
            obj.data.clear_geometry()
            for rule in rules[1:] if obj is self.cage else rules:
                self.check(rule, '"')
        bpy.data.objects.remove(self.cage)
        for rule in rules[1:]:
            self.check(rule, '"Stone" has no faces' if rule == "cage_holds" else "No object named")


class Coil(unittest.TestCase):
    """A spring that a Screw makes of a circle, and an antler that a Skin makes of lines."""

    def setUp(self):
        scenes.reset()
        bm = bmesh.new()
        ring = [bm.verts.new((0.4 + 0.05 * math.cos(k * math.tau / 8), 0, -0.05 * math.sin(k * math.tau / 8))) for k in range(8)]
        for one, two in zip(ring, [*ring[1:], ring[0]]):
            bm.edges.new((one, two))
        self.spring = scenes._placed(bm, "Spring", (0, 0, 0))
        self.screw = self.spring.modifiers.new("Screw", "SCREW")
        self.screw.screw_offset, self.screw.iterations = 0.15, 4
        self.horn = self.antler([(0, 0, 0), (0, 0, 0.4), (0.2, 0, 0.8), (-0.3, 0, 0.8), (0, 0.3, 0.9)], [(0, 1), (1, 2), (1, 3), (1, 4)])

    def antler(self, points, edges, ends=(2, 3, 4)):
        bm = bmesh.new()
        verts = [bm.verts.new(point) for point in points]
        for one, two in edges:
            bm.edges.new((verts[one], verts[two]))
        obj = scenes._placed(bm, "Antler", (2, 0, 0))
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_add(type="SKIN")
        for number, data in enumerate(obj.data.skin_vertices[0].data):
            data.radius = [0.02 if number in ends else 0.06] * 2
        return obj

    def check(self, rule, start="", name="Spring", **more):
        bpy.context.view_layer.update()
        ok, detail = checker._run_check(bpy.context, {"rule": rule, "label": "", "hint": "", "name": name, **more})
        self.assertEqual(ok, not start, detail)
        self.assertTrue(detail.startswith(start), detail)

    def test_good(self):
        for turn in ((0, 0, 0), (math.pi / 2, 0, 0), (0.3, 0.4, 0.5)):
            self.spring.rotation_euler = turn
            for rule in ("coil_turns", "coil_closed", "coil_outward"):
                self.check(rule)
        self.check("limb_tips", name="Antler", count=3)
        self.check("limb_tips_thin", name="Antler")
        self.check("scale_applied", name="Antler", modifiers=True)
        self.check("scale_applied", '"Antler" has no faces', name="Antler")

    def test_applied(self):
        for obj in (self.spring, self.horn):
            apply(obj)
            obj.modifiers.clear()
        self.test_good_shapes()

    def test_good_shapes(self):
        for rule in ("coil_turns", "coil_closed", "coil_outward"):
            self.check(rule)
        self.check("limb_tips", name="Antler", count=3)

    def test_turns(self):
        self.screw.iterations = 2
        self.check("coil_turns", '"Spring" goes around 2 times')
        self.screw.iterations, self.screw.screw_offset = 1, 0
        self.check("coil_turns", '"Spring" goes around once')

    def test_inside_out(self):
        self.screw.use_normal_flip = True
        self.check("coil_outward", 'The faces of "Spring" look inward')

    def test_ribbon(self):
        bm = bmesh.new()
        bm.edges.new([bm.verts.new((0.4, 0, z)) for z in (0, 0.1)])
        bm.to_mesh(self.spring.data)
        bm.free()
        self.check("coil_closed", '"Spring" is a ribbon')
        self.check("coil_turns")

    def test_no_coil(self):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=0.1, matrix=Matrix.Translation((3, 0, 0)))
        bm.to_mesh(self.spring.data)
        bm.free()
        self.spring.modifiers.clear()
        bpy.context.view_layer.update()
        for rule in ("coil_turns",):
            self.assertFalse(checker._run_check(bpy.context, {"rule": rule, "label": "", "hint": "", "name": "Spring"})[0])

    def test_ends(self):
        self.check("limb_tips", '"Antler" has 3 ends', name="Antler", count=4)
        bpy.data.objects.remove(self.horn)
        self.antler([(0, 0, 0), (0, 0, 0.4), (0, 0, 0.8)], [(0, 1), (1, 2)], ends=())
        self.check("limb_tips", '"Antler" has 1 end,', name="Antler", count=3)
        self.check("limb_tips_thin", 'An end of "Antler" is', name="Antler")

    def test_lines_alone(self):
        self.spring.modifiers.clear()
        self.horn.modifiers.clear()
        for name, rule in (("Spring", "coil_turns"), ("Spring", "coil_closed"), ("Spring", "coil_outward"), ("Antler", "limb_tips"), ("Antler", "limb_tips_thin")):
            self.check(rule, f'"{name}" has no faces', name=name)


class Prop(unittest.TestCase):
    """A model of several parts in one collection: a post, a lamp on it and a roof."""

    def setUp(self):
        scenes.reset()
        self.home = bpy.data.collections.new("Lantern")
        bpy.context.scene.collection.children.link(self.home)
        self.post = self.block("Post", (0.2, 0.2, 2), (0, 0, 1))
        self.lamp = self.block("Lamp", (0.3, 0.3, 0.4), (0, 0, 2.2))
        self.roof = self.block("Roof", (0.5, 0.5, 0.1), (0, 0, 2.45))
        self.glow = self.lamp.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        self.glow.default_value = 5

    def block(self, name, size, place):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Diagonal((*size, 1)))
        obj = scenes._placed(bm, name, place)
        obj.data.materials.append(bpy.data.materials.new(name))
        for old in list(obj.users_collection):
            old.objects.unlink(obj)
        self.home.objects.link(obj)
        return obj

    def check(self, rule, start="", **more):
        bpy.context.view_layer.update()
        ok, detail = checker._run_check(bpy.context, {"rule": rule, "label": "", "hint": "", "collection": "Lantern", **more})
        self.assertEqual(ok, not start, detail)
        self.assertTrue(detail.startswith(start), detail)

    def test_good(self):
        for rule in ("stack_order", "parts_joined", "parts_closed", "parts_colored"):
            self.check(rule)
        self.check("model_size", height=[1.8, 4], width=2.5)

    def test_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            bpy.ops.wm.save_as_mainfile(filepath=str(path / "lantern.blend"))
            self.check("parts_fbx", 'No file named "lantern.fbx"', file="lantern.fbx")
            twist = self.post.modifiers.new("Twist", "SIMPLE_DEFORM")
            bpy.ops.export_scene.fbx(filepath=str(path / "lantern.fbx"), apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True)
            self.check("parts_fbx", file="lantern.fbx")
            twist.angle = 0
            self.check("parts_fbx", '"Post" is 1.92 m long in "lantern.fbx", and 2 m now', file="lantern.fbx")

    def test_kinds(self):
        self.check("stack_kinds", "There are 0 of the modifiers of this level. It needs 4")
        self.post.modifiers.new("Twist", "SIMPLE_DEFORM")
        self.post.modifiers.new("Bend", "SIMPLE_DEFORM")
        self.check("stack_kinds", "There is 1 of the modifiers of this level: Simple Deform. It needs 4")
        solidify = self.roof.modifiers.new("Solidify", "SOLIDIFY")
        self.lamp.modifiers.new("Wireframe", "WIREFRAME")
        displace = self.roof.modifiers.new("Displace", "DISPLACE")
        self.check("stack_kinds", count=4)
        displace.strength = 0
        self.check("stack_kinds", 'Displace on "Roof" has Strength at 0')
        displace.strength, solidify.show_render = 1, False
        self.check("stack_kinds", 'Solidify on "Roof" is switched off')
        self.roof.modifiers.remove(solidify)
        self.roof.modifiers.new("Lattice", "LATTICE")
        self.check("stack_kinds", 'Lattice on "Roof" has no lattice at Object')

    def test_order(self):
        for kind in ("BEND", "TWIST"):
            self.post.modifiers.new(kind, "SIMPLE_DEFORM").deform_method = kind
        self.check("stack_order", '"Post": Twist must be above Bend')
        self.post.modifiers.move(1, 0)
        self.check("stack_order")
        self.lamp.modifiers.new("Subdivision", "SUBSURF")
        self.lamp.modifiers.new("Skin", "SKIN")
        self.check("stack_order", '"Lamp": Skin must be above Subdivision')

    def test_in_the_air(self):
        self.roof.location.z += 0.02
        self.check("parts_joined")
        self.roof.location.z += 0.05
        self.check("parts_joined", '"Roof" touches no other part')
        self.lamp.location.x += 1
        self.check("parts_joined", '"Lamp" and 1 more touch no other part')
        self.lamp.location = (0, 0, 1)
        self.check("parts_joined", '"Roof" touches')

    def test_a_flame_in_a_cage(self):
        flame = self.block("Flame", (0.05, 0.05, 0.05), (0, 0, 2.2))
        self.check("parts_joined")
        flame.location.x = 0.4
        self.check("parts_joined", '"Flame" touches')

    def test_size(self):
        self.check("model_size", "It is 2.50 m high", height=[1, 2], width=2.5)
        self.check("model_size", "It is 0.50 m wide", height=[1, 4], width=0.4)
        self.post.location.z = 1.3
        self.check("model_size", 'The lowest part, "Post", starts 30 cm over the floor', height=[1, 4], width=2)
        self.post.location.z = 0.95
        self.check("model_size", height=[1, 4], width=2)
        self.post.location.z = 0.8
        self.check("model_size", 'The lowest part, "Post", goes down to 20 cm under the floor', height=[1, 4], width=2)

    def test_open_part(self):
        bm = bmesh.new()
        bm.from_mesh(self.roof.data)
        bmesh.ops.delete(bm, geom=[bm.faces[:][0]], context="FACES")
        bm.to_mesh(self.roof.data)
        bm.free()
        self.check("parts_closed", '"Roof": The surface has a hole')
        self.roof.modifiers.new("Solidify", "SOLIDIFY").thickness = 0.02
        self.check("parts_closed")

    def test_colors(self):
        self.glow.default_value = 0
        self.check("parts_colored", "No part glows")
        self.roof.data.materials.clear()
        self.check("parts_colored", '"Roof" has no material yet')

    def test_no_collection(self):
        bpy.data.collections.remove(self.home)
        for rule in ("stack_kinds", "stack_order", "parts_joined", "parts_closed", "parts_colored"):
            self.assertFalse(checker._run_check(bpy.context, {"rule": rule, "label": "", "hint": "", "collection": "Lantern"})[0])


if __name__ == "__main__":
    unittest.main()
