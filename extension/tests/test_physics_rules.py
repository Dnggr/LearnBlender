"""Tests of the rules of lessons 12-01 and 12-02: bodies that hold and do not overlap, a fall that is saved as keyframes, and cloth."""

import unittest
from math import radians, sin

import bpy
from mathutils import Vector

import scenes
from blearn import checker, physics_rules

FALL = {"pieces": "Crate", "name": "Ball", "least": 3}
END = 60
HIT = 20


def body(obj, kind="ACTIVE", shape="CONVEX_HULL", mass=1.0):
    """Makes a rigid body. The operators need a window for it, and here only the settings count."""
    bpy.context.view_layer.objects.active = obj
    with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj], selected_editable_objects=[obj]):
        bpy.ops.rigidbody.object_add(type=kind)
    obj.rigid_body.collision_shape, obj.rigid_body.mass = shape, mass
    return obj


def box(name, size, at, **options):
    obj = scenes.make_box(size=size, name=name)
    obj.location = at
    return body(obj, **options)


def keys(obj, places, turns=()):
    """A keyframe in each frame from 1 to END, straight between (frame, place)s, as the bake makes them."""
    for frame in range(1, END + 1):
        for path, listed in (("location", places), ("rotation_euler", turns)):
            if not listed:
                continue
            before = max((one for one in listed if one[0] <= frame), key=lambda one: one[0])
            after = min((one for one in listed if one[0] >= frame), key=lambda one: one[0])
            part = (frame - before[0]) / (after[0] - before[0]) if after[0] > before[0] else 0
            setattr(obj, path, Vector(before[1]).lerp(Vector(after[1]), part))
            obj.keyframe_insert(path, frame=frame)


class PhysicsRulesTest(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        bpy.context.scene.frame_end = END
        self.floor = box("Floor", (6, 6, 0.4), (0, 0, -0.2), kind="PASSIVE")
        self.crates = [box("Crate" + (f".{number:03}" if number else ""), (0.4, 0.4, 0.4), (0, 0, 0.2 + 0.4 * number)) for number in range(3)]
        self.ball = box("Ball", (0.4, 0.4, 0.4), (0, -2, 0.2), mass=10)

    def fall(self, roll=0.2, end_at=(0, 2.5, 0.2)):
        """The ball comes, and at HIT the two upper crates begin to fall."""
        keys(self.ball, [(1, (0, -2, 0.2)), (HIT, (0, -0.4, roll)), (END, end_at)])
        keys(self.crates[0], [(1, (0, 0, 0.2)), (END, (0, 0, 0.2))])
        for number, crate in enumerate(self.crates[1:], 1):
            above = 0.2 + 0.4 * number
            keys(crate, [(1, (0, 0, above)), (HIT, (0, 0, above)), (50, (0, 0.8 * number, 0.2)), (END, (0, 0.8 * number, 0.2))], [(1, (0, 0, 0)), (HIT, (0, 0, 0)), (50, (radians(90), 0, 0)), (END, (radians(90), 0, 0))])
        self.set_frame(1)

    def set_frame(self, frame):
        bpy.context.scene.frame_set(frame)

    def check(self, rule, detail="", **params):
        """The detail starts with this, or the check passes. The frame stays."""
        bpy.context.view_layer.update()
        frame = bpy.context.scene.frame_current
        passed, found = checker.check_now(bpy.context, {"rule": rule, "label": "", "hint": "", **params})[:2]
        self.assertEqual(bpy.context.scene.frame_current, frame)
        self.assertEqual(passed, not detail, found)
        self.assertTrue(found.startswith(detail), found)

    # body_holds

    def test_a_passive_floor_holds(self):
        self.check("body_holds", name="Floor")

    def test_a_floor_that_does_not_hold(self):
        self.floor.rigid_body.type = "ACTIVE"
        self.check("body_holds", '"Floor" is Active, so it falls too', name="Floor")
        self.floor.rigid_body.type, self.floor.rigid_body.collision_shape = "PASSIVE", "SPHERE"
        self.check("body_holds", '"Floor" has the Shape Sphere, which is not its real form', name="Floor")
        self.check("body_holds", 'No object named "Ramp"', name="Ramp")
        scenes.make_box(name="Ramp")
        self.check("body_holds", '"Ramp" is no rigid body', name="Ramp")

    def test_a_hollow_body_needs_the_shape_mesh(self):
        ramp = scenes.make_box(size=(2, 2, 2), name="Ramp")
        # a U: the middle of the top is pressed in
        import bmesh

        bm = bmesh.new()
        bm.from_mesh(ramp.data)
        top = max(bm.faces, key=lambda face: face.calc_center_median().z)
        bmesh.ops.inset_region(bm, faces=[top], thickness=0.2)
        for vert in top.verts:
            vert.co.z -= 1.5
        bm.to_mesh(ramp.data)
        bm.free()
        ramp.location.x = 10
        body(ramp, "PASSIVE")
        self.check("body_holds", '"Ramp" is hollow, and its Shape is Convex Hull', name="Ramp")
        ramp.rigid_body.collision_shape = "MESH"
        self.check("body_holds", name="Ramp")

    # bodies_apart

    def apart(self, detail="", least=3):
        self.check("bodies_apart", detail, pieces="Crate", names=["Floor", "Ball"], least=least)

    def test_bodies_that_touch_pass(self):
        self.apart()

    def test_bodies_in_each_other(self):
        self.crates[1].location.z -= 0.1
        self.apart('"Crate" is 10 cm inside "Crate.001" when the simulation starts')

    def test_a_crate_in_the_floor(self):
        self.crates[0].location.z = 0.12
        self.apart('"Crate" is 8 cm inside "Floor"')

    def test_too_few_crates(self):
        self.apart('There are 3 objects with a name that starts with "Crate", needs 6 or more', least=6)

    def test_the_first_frame_counts_after_the_bake(self):
        self.fall()
        self.set_frame(END)
        self.apart()

    # The fall.

    def test_a_good_fall_passes_in_any_frame(self):
        self.fall()
        for frame in (1, 30, END):
            self.set_frame(frame)
            self.check("fall_saved", **FALL)
            self.check("stands_first", **FALL)
            self.check("falls_down", **FALL)
            self.check("lies_on_ground", on="Floor", **FALL)
            self.check("fall_fits", shortest=48, longest=160, **FALL)

    def test_before_the_bake(self):
        not_yet = physics_rules.NOT_YET
        self.check("fall_saved", "Nothing is saved as keyframes yet", **FALL)
        self.check("stands_first", not_yet, **FALL)
        self.check("falls_down", not_yet, **FALL)
        self.check("lies_on_ground", not_yet, on="Floor", **FALL)
        self.check("fall_fits", not_yet, shortest=48, longest=160, **FALL)

    def test_wrong_settings_show_before_the_bake(self):
        self.ball.rigid_body.mass = 1
        self.check("falls_down", '"Ball" weighs 1 kg and a piece 1 kg', **FALL)
        self.crates[0].rigid_body.collision_shape = "SPHERE"
        self.check("lies_on_ground", '"Crate" has the Shape Sphere', on="Floor", **FALL)
        self.crates[1].rigid_body.type = "PASSIVE"
        self.check("fall_saved", '"Crate.001" is Passive', **FALL)
        scenes.make_box(name="Crate.009")
        self.check("fall_saved", '"Crate.009" is no rigid body', **FALL)

    def test_the_ball_without_keyframes(self):
        self.fall()
        self.ball.animation_data_clear()
        self.check("fall_saved", '"Ball" is not saved as keyframes yet', **FALL)

    def test_a_tower_that_falls_too_early(self):
        self.fall()
        self.ball.animation_data_clear()
        keys(self.ball, [(1, (0, -2.4, 0.2)), (END, (0, -2.0, 0.2))])
        self.check("stands_first", '"Crate.001" moves at frame', **FALL)

    def test_nothing_falls(self):
        for obj in (*self.crates, self.ball):
            keys(obj, [(1, obj.location.copy()), (END, obj.location.copy())])
        self.check("falls_down", "0 of 3 pieces are knocked down, needs 2 or more", **FALL)
        self.check("stands_first", **FALL)

    def test_a_crate_below_the_floor_or_in_the_air(self):
        self.fall()
        last = self.crates[2]
        last.animation_data_clear()
        keys(last, [(1, (0, 0, 1.0)), (HIT, (0, 0, 1.0)), (END, (4, 0, -3))])
        self.check("lies_on_ground", '"Crate.002" is below "Floor" at the end', on="Floor", **FALL)
        last.animation_data_clear()
        keys(last, [(1, (0, 0, 1.0)), (HIT, (0, 0, 1.0)), (END, (2, 0, 3))])
        self.check("lies_on_ground", '"Crate.002" is still in the air in the last frame', on="Floor", **FALL)

    def test_a_timeline_that_does_not_fit(self):
        self.fall()
        bpy.context.scene.frame_end = 250
        self.check("fall_fits", "Start is 1 and End is 250", shortest=48, longest=160, **FALL)
        bpy.context.scene.frame_end = 90
        self.check("fall_fits", "The keyframes go from 1 to 60", shortest=48, longest=160, **FALL)

    def test_only_one_check_gives_advice_before_the_bake(self):
        for rule in ("stands_first", "falls_down"):
            self.assertTrue(physics_rules.nothing_moved_yet(bpy.context, {"rule": rule, "label": "", "hint": "", **FALL}))
        self.assertFalse(physics_rules.nothing_moved_yet(bpy.context, {"rule": "fall_saved", **FALL}))
        self.ball.rigid_body.mass = 1
        self.assertFalse(physics_rules.nothing_moved_yet(bpy.context, {"rule": "falls_down", **FALL}))


FLAG = {"name": "Flag", "to": "Pole"}
STILL = {"name": "Flag Still", "of": "Flag"}


def sheet(name, across=8, down=6, wave=0.0, droop=0.0, start=0.1):
    """An upright grid beside the pole, 1.2 m long and 0.8 m high. With `wave` and `droop` it has the form of a cloth in some frame."""
    long, high = 1.2, 0.8
    points = []
    for row in range(down + 1):
        for column in range(across + 1):
            part = column / across
            x = start + part * long * (1 - droop)
            points.append((x, wave * sin(part * 7), 1.6 + high * row / down - part * droop * long))
    faces = [(i + j * (across + 1), i + 1 + j * (across + 1), i + 1 + (j + 1) * (across + 1), i + (j + 1) * (across + 1)) for j in range(down) for i in range(across)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    return scenes.add_object(name, mesh)


class ClothRulesTest(unittest.TestCase):
    check = PhysicsRulesTest.check

    def setUp(self):
        scenes.reset()
        self.pole = scenes.make_cylinder(radius=0.04, depth=2.4, name="Pole")
        self.pole.location.z = 1.2
        self.pole.modifiers.new("Collision", "COLLISION")
        self.flag = sheet("Flag")
        self.group = self.flag.vertex_groups.new(name="Pin")
        self.pin(lambda x, z: x < 0.11)
        self.cloth = self.flag.modifiers.new("Cloth", "CLOTH")
        self.cloth.settings.vertex_group_mass = "Pin"
        bpy.ops.object.effector_add(type="WIND")
        self.wind = bpy.context.object
        self.wind.name = "Wind"
        self.wind.field.strength = 1500
        self.wind.rotation_euler.y = radians(90)
        self.still = sheet("Flag Still", wave=0.1)

    def pin(self, wanted):
        self.group.remove(range(len(self.flag.data.vertices)))
        self.group.add([vert.index for vert in self.flag.data.vertices if wanted(vert.co.x, vert.co.z)], 1, "REPLACE")

    # cloth_pinned

    def test_the_edge_at_the_pole_is_pinned(self):
        self.check("cloth_pinned", **FLAG)
        self.pin(lambda x, z: x < 0.11 and not 1.61 < z < 2.39)
        self.check("cloth_pinned", **FLAG)

    def test_a_flag_that_is_not_held(self):
        self.pin(lambda x, z: False)
        self.check("cloth_pinned", 'No point is in the vertex group "Pin"', **FLAG)
        self.cloth.settings.vertex_group_mass = ""
        self.check("cloth_pinned", '"Flag" has no Pin Group', **FLAG)
        self.flag.modifiers.clear()
        self.check("cloth_pinned", '"Flag" is no cloth yet', **FLAG)

    def test_the_wrong_points_are_pinned(self):
        self.pin(lambda x, z: True)
        self.check("cloth_pinned", "63 of 63 points are pinned", **FLAG)
        self.pin(lambda x, z: x > 1.29)
        self.check("cloth_pinned", "A pinned point is 126 cm away", **FLAG)
        self.pin(lambda x, z: x < 0.11 and z > 2.39)
        self.check("cloth_pinned", "It is pinned in only one place", **FLAG)

    def test_a_flag_that_lies_on_its_side(self):
        self.flag.rotation_euler.x = radians(90)
        self.check("cloth_pinned", '"Flag" lies flat beside "Pole"', **FLAG)

    # cloth_fine, collides

    def test_enough_faces(self):
        self.check("cloth_fine", name="Flag")
        self.flag.scale = (2, 2, 2)
        self.check("cloth_fine", name="Flag")
        self.check("cloth_fine", "A face is 30 cm long", name="Flag", across=20)
        self.flag.modifiers.new("Subdivision", "SUBSURF").levels = 2
        self.check("cloth_fine", "A face is 30 cm long", name="Flag", across=20)  # it is after Cloth
        self.flag.modifiers.move(1, 0)
        self.check("cloth_fine", name="Flag", across=20)

    def test_the_pole_stops_the_cloth(self):
        self.check("collides", name="Pole")
        self.pole.modifiers.clear()
        self.check("collides", '"Pole" has no Collision', name="Pole")

    # wind_blows

    def test_the_wind_blows_along_the_flag(self):
        self.check("wind_blows", **FLAG)
        self.wind.rotation_euler.z = radians(60)
        self.check("wind_blows", **FLAG)

    def test_the_wind_blows_elsewhere(self):
        for turn, says in ((90, 'across "Flag"'), (180, 'from the free end toward "Pole"')):
            self.wind.rotation_euler.z = radians(turn)
            self.check("wind_blows", f"The wind blows {says}", **FLAG)
        self.wind.field.strength = -1500  # it blows against its arrow
        self.check("wind_blows", **FLAG)

    def test_no_wind(self):
        self.wind.field.strength = 0
        self.check("wind_blows", '"Wind" has the Strength 0', **FLAG)
        bpy.data.objects.remove(self.wind)
        self.check("wind_blows", "There is no Wind", **FLAG)

    # still_mesh, still_carried, still_apart

    def test_a_good_still_flag(self):
        self.check("still_mesh", at_most=2000, **STILL)
        self.check("still_carried", to="Pole", **STILL)
        self.check("still_apart", to="Pole", **STILL)

    def test_a_still_flag_that_no_game_can_use(self):
        self.check("still_mesh", '"Flag Still" has 96 triangles', at_most=50, **STILL)
        self.still.modifiers.new("Solidify", "SOLIDIFY")
        self.check("still_mesh", '"Flag Still" still has the modifier Solidify', at_most=2000, **STILL)
        self.still.modifiers.new("Cloth", "CLOTH")
        self.check("still_mesh", '"Flag Still" is still a cloth that moves', at_most=2000, **STILL)

    def test_a_still_flag_of_the_first_frame(self):
        bpy.data.objects.remove(self.still)
        sheet("Flag Still")
        self.check("still_mesh", '"Flag Still" is flat, as "Flag" is in the first frame', at_most=2000, **STILL)
        for rule in ("still_carried", "still_apart"):
            self.check(rule, physics_rules.NO_STILL, to="Pole", **STILL)
            self.assertTrue(physics_rules.nothing_moved_yet(bpy.context, {"rule": rule, "label": "", "hint": "", "to": "Pole", **STILL}))

    def test_a_still_flag_that_hangs_down(self):
        bpy.data.objects.remove(self.still)
        sheet("Flag Still", wave=0.05, droop=0.7)
        self.check("still_carried", '"Flag Still" hangs down beside "Pole"', to="Pole", **STILL)

    def test_a_still_flag_in_the_pole(self):
        self.still.location.x = -0.12
        self.check("still_apart", '"Flag Still" goes through "Pole"', to="Pole", **STILL)
        self.still.location.x = -0.05
        self.check("still_apart", to="Pole", **STILL)
