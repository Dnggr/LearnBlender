"""Tests for the rules of level 6: names, parents, mirror images and places of bones."""

import math
import unittest

import bmesh
import bpy
from blearn import checker, rig_rules

import scenes
from mathutils import Matrix

RIG = "Rig"
BONES = {
    "Hips": ((0, 0, 0.9), (0, 0, 1.1), None),
    "Leg.L": ((0.2, 0, 0.9), (0.2, 0, 0.1), "Hips"),
    "Leg.R": ((-0.2, 0, 0.9), (-0.2, 0, 0.1), "Hips"),
}


def click(obj):
    for other in bpy.context.scene.objects:
        other.select_set(other is obj)
    bpy.context.view_layer.objects.active = obj


def rig(changes=None, name=RIG):
    """An armature with hips and two legs. A change of None takes a bone away."""
    obj = bpy.data.objects.new(name, bpy.data.armatures.new(name))
    bpy.context.scene.collection.objects.link(obj)
    click(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = {bone: place for bone, place in {**BONES, **(changes or {})}.items() if place}
    for bone, (head, tail, _parent) in bones.items():
        made = obj.data.edit_bones.new(bone)
        made.head, made.tail = head, tail
    for bone, (_head, _tail, parent) in bones.items():
        if parent in bones:
            obj.data.edit_bones[bone].parent = obj.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    return obj


def block(size=(0.6, 0.4, 1.2), middle=(0, 0, 0.6), name="Body"):
    bpy.ops.mesh.primitive_cube_add(size=1, location=middle)
    obj = bpy.context.object
    obj.name, obj.scale = name, size
    bpy.context.view_layer.update()
    return obj


class RigRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def check(self, rule, wanted=None, **options):
        """The detail must start with `wanted`, or the check must pass without it. The same in Edit Mode and Pose Mode."""
        obj = bpy.context.scene.objects.get(RIG)
        modes = ("OBJECT", "EDIT", "POSE") if obj and obj.type == "ARMATURE" else ("OBJECT",)
        for mode in modes:
            if len(modes) > 1:
                click(obj)
                bpy.ops.object.mode_set(mode=mode)
            ok, detail = rig_rules.RIG_RULES[rule](bpy.context, **options)
            if len(modes) > 1:
                bpy.ops.object.mode_set(mode="OBJECT")
            self.assertEqual(ok, wanted is None, (mode, detail))
            self.assertTrue(detail.startswith(wanted or ""), (mode, detail))
            if ok:
                self.assertEqual(detail, "")

    def test_armature_exists(self):
        self.check("armature_exists", 'No object named "Rig"', rig=RIG)
        block(name=RIG)
        self.check("armature_exists", '"Rig" is not an armature', rig=RIG)
        scenes.reset()
        rig({name: None for name in BONES})
        self.check("armature_exists", '"Rig" has no bones', rig=RIG)
        scenes.reset()
        rig()
        self.check("armature_exists", rig=RIG)

    def test_names(self):
        rig({"leg l": BONES["Leg.L"], "Leg.L": None})
        self.check("bones_exist", rig=RIG, bones=["Hips", "Leg.R"])
        self.check("bones_exist", 'There is no bone named "Leg.L". There is one named "leg l"', rig=RIG, bones=["Hips", "Leg.L"])
        self.check("bones_exist", 'There is no bone named "A", "B", "C" and 1 more', rig=RIG, bones=["A", "B", "C", "D"])

    def test_a_new_bone_counts_in_edit_mode(self):
        obj = rig()
        click(obj)
        bpy.ops.object.mode_set(mode="EDIT")
        obj.data.edit_bones.new("Tail").tail = (0, 0, 1)
        self.assertTrue(rig_rules.bones_exist(bpy.context, RIG, ["Tail"])[0])

    def test_parents(self):
        rig({"Leg.R": (*BONES["Leg.R"][:2], None)})
        self.check("bone_parents", rig=RIG, parents={"Leg.L": "Hips"})
        self.check("bone_parents", '"Leg.R" hangs on no bone, needs "Hips"', rig=RIG, parents={"Leg.L": "Hips", "Leg.R": "Hips"})
        self.check("bone_parents", '"Leg.L" hangs on "Hips", needs "Leg.R". 1 more is wrong', rig=RIG, parents={"Leg.L": "Leg.R", "Leg.R": "Leg.L"})
        self.check("bone_parents", 'There is no bone named "Toe"', rig=RIG, parents={"Toe": "Hips"})

    def test_mirrored(self):
        rig()
        self.check("bones_mirrored", rig=RIG)
        for change, wanted in (
            ({"Leg.R": None}, '"Leg.L" has no partner'),
            ({"Leg.R": ((-0.2, 0, 0.9), (-0.3, 0, 0.1), "Hips")}, '"Leg.L" and "Leg.R" are not mirror images'),
            ({"Leg.L": BONES["Leg.R"], "Leg.R": BONES["Leg.L"]}, '"Leg.L" is on the right side'),
            ({"Leg.L": None, "Leg.R": None}, "No bone has .L or .R"),
        ):
            scenes.reset()
            rig(change)
            self.check("bones_mirrored", wanted, rig=RIG)

    def test_mirrored_wherever_the_armature_stands(self):
        obj = rig()
        # Symmetrize has its mirror in the armature, so a rig beside the middle is still as good.
        for place, turn in (((2, 1, 0), 0), ((0, 0, 0), math.pi / 2)):
            obj.location, obj.rotation_euler.z = place, turn
            bpy.context.view_layer.update()
            self.check("bones_mirrored", rig=RIG)

    def test_inside(self):
        rig()
        body = block()
        self.check("bones_inside", rig=RIG, name="Body")
        body.scale.x = 0.3
        bpy.context.view_layer.update()
        self.check("bones_inside", '"Leg.L", "Leg.R" reach out of "Body"', rig=RIG, name="Body")
        self.check("bones_inside", rig=RIG, name="Body", bones=["Hips"])
        bpy.context.scene.objects[RIG].data.bones["Leg.L"].use_deform = False
        self.check("bones_inside", '"Leg.R" reaches out of "Body"', rig=RIG, name="Body")
        self.check("bones_inside", 'No object named "Nobody"', rig=RIG, name="Nobody")

    def test_a_pose_does_not_count(self):
        obj = rig()
        body = block()
        click(body)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        obj.pose.bones["Hips"].location = (0, 5, 0)
        bpy.context.view_layer.update()
        self.check("bones_inside", rig=RIG, name="Body")
        self.check("bone_ends", rig=RIG, name="Body", ends={"Leg.L": [0, 0.2]})

    def test_ends(self):
        rig()
        block()
        self.check("bone_ends", rig=RIG, name="Body", ends={"Leg.L": [0, 0.2], "Hips": [0.8, 1]})
        self.check("bone_ends", 'The tip of "Leg.L" is too low: at 8% of the height, needs 20% to 30%', rig=RIG, name="Body", ends={"Leg.L": [0.2, 0.3]})
        self.check("bone_ends", rig=RIG, name="Body", ends={"Leg.L": [0, 0.2], "Toe": [0, 0.1]})
        self.check("bone_ends", 'There is no bone named "Toe"', rig=RIG, name="Body", ends={"Toe": [0, 0.1]})
        self.check("bone_ends", 'The tip of "Hips" is too high', rig=RIG, name="Body", ends={"Hips": [0.2, 0.3]})

    def bound(self):
        obj, body = rig(), block()
        click(body)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        return obj, body

    def test_follows_rig(self):
        obj, body = self.bound()
        self.check("follows_rig", rig=RIG, name="Body")
        body.modifiers[0].show_viewport = False
        self.check("follows_rig", 'The Armature modifier of "Body" is switched off', rig=RIG, name="Body")
        body.modifiers[0].show_viewport = True
        body.modifiers.new("Two", "ARMATURE").object = obj
        self.check("follows_rig", '"Body" has 2 Armature modifiers', rig=RIG, name="Body")
        body.modifiers.remove(body.modifiers[0])
        body.modifiers[0].object = None
        self.check("follows_rig", 'The Armature modifier of "Body" is for no object, needs "Rig"', rig=RIG, name="Body")
        body.modifiers[0].object = obj
        for group in body.vertex_groups:
            group.remove([0])
        self.check("follows_rig", "1 point of 8 follows no bone", rig=RIG, name="Body")
        body.modifiers.clear()
        self.check("follows_rig", '"Body" has no Armature modifier', rig=RIG, name="Body")

    def test_weights_of_a_bone_that_moves_nothing_do_not_count(self):
        obj, _body = self.bound()
        for bone in obj.data.bones:
            bone.use_deform = False
        self.check("follows_rig", "8 points of 8 follow no bone", rig=RIG, name="Body")

    def test_hangs_on_bone(self):
        obj, ball = rig(), block((0.1, 0.1, 0.1), (0.2, 0, 0.5), "Ball")
        self.check("hangs_on_bone", '"Ball" hangs on nothing, needs the bone "Leg.L" of "Rig"', rig=RIG, name="Ball", bone="Leg.L")
        ball.parent = obj
        self.check("hangs_on_bone", '"Ball" hangs on all of "Rig"', rig=RIG, name="Ball", bone="Leg.L")
        place = ball.matrix_world.copy()
        ball.parent_type, ball.parent_bone = "BONE", "Leg.L"
        bpy.context.view_layer.update()
        ball.matrix_world = place
        bpy.context.view_layer.update()
        self.check("hangs_on_bone", rig=RIG, name="Ball", bone="Leg.L", within=0.06)
        self.check("hangs_on_bone", '"Ball" hangs on the bone "Leg.L", needs "Leg.R"', rig=RIG, name="Ball", bone="Leg.R")
        self.check("hangs_on_bone", 'There is no bone named "Arm"', rig=RIG, name="Ball", bone="Arm")
        obj.pose.bones["Leg.L"].rotation_quaternion = (0.7, 0.7, 0, 0)
        bpy.context.view_layer.update()
        self.check("hangs_on_bone", rig=RIG, name="Ball", bone="Leg.L", within=0.06)
        ball.location.x += 1
        bpy.context.view_layer.update()
        self.check("hangs_on_bone", '"Ball" is ', rig=RIG, name="Ball", bone="Leg.L", within=0.06)

    def test_what_hangs_there_has_no_faces(self):
        obj = rig()
        for points, edges in (([], []), ([(0.2, 0, 0.5), (0.2, 0, 0.6)], [(0, 1)])):
            mesh = bpy.data.meshes.new("Stick")
            mesh.from_pydata(points, edges, [])
            stick = bpy.data.objects.new("Stick", mesh)
            bpy.context.scene.collection.objects.link(stick)
            stick.parent, stick.parent_type, stick.parent_bone = obj, "BONE", "Leg.L"
            bpy.context.view_layer.update()
            self.check("hangs_on_bone", '"Stick" has no faces', rig=RIG, name="Stick", bone="Leg.L", within=0.06)
            bpy.data.objects.remove(stick)

    def test_a_bone_that_was_just_made_has_no_pose_yet(self):
        obj, ball = rig(), block((0.1, 0.1, 0.1), (0.2, 0, 0.5), "Ball")
        ball.parent, ball.parent_type, ball.parent_bone = obj, "BONE", "Arm"
        click(obj)
        bpy.ops.object.mode_set(mode="EDIT")
        for name in ("Arm", "Look"):
            bone = obj.data.edit_bones.new(name)
            bone.head, bone.tail = (1, 0, 0), (1, 0, 1)
        limits = {"bone_looks_at": {"target": "Look", "front": [0, -1, 0]}, "bone_copies": {"source": "Look"}, "bone_has_ik": {"target": "Look", "pole": "Look"}}
        limits |= {"bone_limited": {"axis": "X", "low": [0, 0], "high": [1, 1]}, "bone_moved": {"direction": [0, 0, 1], "least": 1}, "hangs_on_bone": {"name": "Ball", "within": 0.05}}
        for rule, options in limits.items():
            result = rig_rules.RIG_RULES[rule](bpy.context, rig=RIG, bone="Arm", **options)
            both = "target" in options or "source" in options
            new = '"Arm", "Look" are' if both else '"Arm" is'
            self.assertEqual(result, (False, f"{new} new. Press Tab to leave Edit Mode, then check again"), rule)
        obj.pose.bones["Leg.L"].constraints.new("DAMPED_TRACK")
        result = rig_rules.bone_looks_at(bpy.context, RIG, "Leg.L", "Look", [0, -1, 0])
        self.assertEqual(result, (False, '"Look" is new. Press Tab to leave Edit Mode, then check again'))
        bpy.ops.object.mode_set(mode="OBJECT")

    def test_a_linked_duplicate_in_edit_mode_shows_the_new_bones(self):
        obj = rig()
        twin = obj.copy()
        bpy.context.scene.collection.objects.link(twin)
        click(twin)
        bpy.ops.object.mode_set(mode="EDIT")
        obj.data.edit_bones.new("Arm").tail = (0, 0, 1)
        self.assertEqual(rig_rules.bones_exist(bpy.context, RIG, ["Arm"]), rig_rules.OK)
        bpy.ops.object.mode_set(mode="OBJECT")

    def weigh(self, body, **weights):
        """Gives the first point these weights and no other."""
        for group in body.vertex_groups:
            group.remove([0])
        for name, weight in weights.items():
            body.vertex_groups[name.replace("_", ".")].add([0], weight, "REPLACE")

    def test_region_follows(self):
        obj, body = self.bound()
        for vert in body.data.vertices:
            for group in body.vertex_groups:
                group.remove([vert.index])
            body.vertex_groups["Hips"].add([vert.index], 0.5, "REPLACE")
        box = {"low": [-9, -9, -9], "high": [9, 9, 9]}
        # A share counts, so weights that add up to less are fine here.
        self.check("region_follows", rig=RIG, name="Body", bone="Hips", **box)
        self.weigh(body, Hips=0.6, Leg_L=0.4)
        self.check("region_follows", '1 of 8 points there follow "Hips" too little, and one of them follows "Leg.L" with 0.40', rig=RIG, name="Body", bone="Hips", **box)
        self.check("region_follows", rig=RIG, name="Body", bone="Hips", least=0.6, **box)
        self.check("region_follows", '"Body" has no points where "Hips" is', rig=RIG, name="Body", bone="Hips", low=[5, 5, 5], high=[6, 6, 6])
        self.check("region_follows", 'There is no bone named "Arm"', rig=RIG, name="Body", bone="Arm", **box)
        # The two move together, and the box moves with them.
        corner = obj.matrix_world.inverted() @ body.matrix_world @ body.data.vertices[0].co
        small = {"low": [value - 0.01 for value in corner], "high": [value + 0.01 for value in corner]}
        obj.location.x = 3
        bpy.context.view_layer.update()
        self.check("region_follows", "1 of 1 points", rig=RIG, name="Body", bone="Hips", **small)

    def test_below_follows(self):
        _obj, body = self.bound()
        low = {"rig": RIG, "name": "Body", "bone": "Leg.L"}
        lower = [vert.index for vert in body.data.vertices if vert.co.z < 0]
        for vert in lower:
            for group in body.vertex_groups:
                group.remove([vert])
            body.vertex_groups["Leg.L"].add([vert], 1, "REPLACE")
        self.check("below_follows", **low)
        for vert in lower:
            body.vertex_groups["Hips"].add([vert], 1, "REPLACE")
        self.check("below_follows", '2 of 2 points there follow "Leg.L" too little', **low)

    def cross(self, wide=1.6, arms=None, name="Body"):
        """A body of three boxes: a trunk and an arm on each side, up to `wide` across. Its hands hang where `arms` says."""
        bm = bmesh.new()
        for size, middle in (((0.4, 0.3, 1.8), (0, 0, 0.9)), *(((wide / 2 - 0.1, 0.2, 0.2), (side * (wide / 2 + 0.1) / 2, 0, 1.4)) for side in (-1, 1))):
            made = bmesh.ops.create_cube(bm, size=1)["verts"]
            bmesh.ops.scale(bm, vec=size, verts=made)
            bmesh.ops.translate(bm, vec=middle, verts=made)
        body = scenes._placed(bm, name, (0, 0, 0))
        hands = arms or {side: ((0.6, 0, 1.4), (0.75, 0, 1.4)) for side in "LR"}
        turned = {"L": 1, "R": -1}
        obj = rig({"Leg.L": None, "Leg.R": None, **{f"Hand.{side}": (*[(turned[side] * x, y, z) for x, y, z in ends], "Hips") for side, ends in hands.items()}})
        body.parent = obj
        body.modifiers.new("Armature", "ARMATURE").object = obj
        bpy.context.view_layer.update()
        return obj, body

    # What the painted body of a lesson hangs on: its corners, and the rig of another fighter whose hands are lower.
    CROSS = {"rig": RIG, "name": "Body", "arms": ["Hand", "Tail"], "places": [[x, y, z] for x in (-0.8, 0.8) for y in (-0.1, 0.1) for z in (1.3, 1.5)] + [[x, y, z] for x in (-0.2, 0.2) for y in (-0.15, 0.15) for z in (0, 1.8)]}
    LOW = ((0.6, 0, 1.2), (0.7, 0, 1.1))

    def test_the_body_of_a_lesson_on_the_rig_of_another_fighter(self):
        self.cross()
        self.check("arms_in_given_body", **self.CROSS)
        scenes.reset()
        obj, body = self.cross(arms={"L": self.LOW, "R": self.LOW})
        wrong = '"Hand.L" and "Hand.R" stick 20 cm out of "Body". This body does not fit this rig'
        self.check("arms_in_given_body", wrong, **self.CROSS)
        self.assertEqual(rig_rules.arms_in_given_body(bpy.context, **self.CROSS).place.parts, ("Hand.L", "Hand.R"))
        # Where it stands and how it is posed change nothing, and neither does the mode of the body.
        obj.location, obj.rotation_euler.z = (3, 1, 0.2), -1.2
        obj.pose.bones["Hand.L"].rotation_mode = "XYZ"
        obj.pose.bones["Hand.L"].rotation_euler.x = 1
        bpy.context.view_layer.update()
        self.check("arms_in_given_body", wrong, **self.CROSS)
        click(body)
        for mode in ("EDIT", "WEIGHT_PAINT", "OBJECT"):
            bpy.ops.object.mode_set(mode=mode)
            self.assertEqual(rig_rules.arms_in_given_body(bpy.context, **self.CROSS)[:], (False, wrong), mode)

    def test_hands_outside_a_body_that_may_be_right(self):
        """Any other body: its hands can be objects of their own, float, or be missing. A single long bone can hold a weapon."""
        inside = ((0.6, 0, 1.4), (0.75, 0, 1.4))
        for arms, wide in (({"L": self.LOW, "R": self.LOW}, 1.2), ({"L": self.LOW, "R": self.LOW}, 2), ({"L": inside, "R": self.LOW}, 1.6), ({"R": self.LOW}, 1.6), ({"L": ((0.6, 0, 1.4), (0.84, 0, 1.4)), "R": ((0.6, 0, 1.4), (0.84, 0, 1.4))}, 1.6)):
            scenes.reset()
            self.cross(wide, arms)
            self.check("arms_in_given_body", **self.CROSS)
        scenes.reset()
        obj, body = self.cross(arms={"L": self.LOW, "R": self.LOW})
        for bone in obj.data.bones:
            bone.use_deform = False
        self.check("arms_in_given_body", **self.CROSS)
        for bone in obj.data.bones:
            bone.use_deform = True
        # Only one half yet, and a mirror for the other.
        click(body)
        bpy.ops.object.mode_set(mode="EDIT")
        bm = bmesh.from_edit_mesh(body.data)
        bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if vert.co.x < 0], context="VERTS")
        bpy.ops.object.mode_set(mode="OBJECT")
        body.modifiers.new("Mirror", "MIRROR")
        self.check("arms_in_given_body", **self.CROSS)

    def test_the_body_of_a_lesson_without_a_rig(self):
        block()
        self.check("arms_in_given_body", 'No object named "Rig"', **self.CROSS)
        rig()
        self.check("arms_in_given_body", **self.CROSS)
        self.check("arms_in_given_body", 'No object named "Nobody"', **{**self.CROSS, "name": "Nobody"})

    def test_none_above_follow(self):
        _obj, body = self.bound()
        legs = {"rig": RIG, "name": "Body", "bones": ["Leg.L", "Leg.R"], "above": "Leg.L"}
        top = max(body.data.vertices, key=lambda vert: vert.co.z).index
        for vert in body.data.vertices:
            for group in body.vertex_groups:
                group.remove([vert.index])
            body.vertex_groups["Hips"].add([vert.index], 1, "REPLACE")
        self.check("none_above_follow", **legs)
        # A little is what automatic weights give, too.
        body.vertex_groups["Leg.R"].add([top], 0.1, "REPLACE")
        self.check("none_above_follow", **legs)
        body.vertex_groups["Leg.R"].add([top], 0.5, "REPLACE")
        self.check("none_above_follow", '1 point above the middle of "Leg.L" follows "Leg.R"', **legs)
        self.check("none_above_follow", 'There is no bone named "Toe"', **{**legs, "above": "Toe"})

    def test_below_follows_beside_the_middle(self):
        obj, body = self.bound()
        for vert in body.data.vertices:
            side = "Leg.L" if vert.co.x > 0 else "Leg.R"
            if vert.co.z < 0:
                for group in body.vertex_groups:
                    group.remove([vert.index])
                body.vertex_groups[side].add([vert.index], 1, "REPLACE")
        obj.location.x = 3
        bpy.context.view_layer.update()
        for bone in ("Leg.L", "Leg.R"):
            self.check("below_follows", rig=RIG, name="Body", bone=bone)

    def test_weights_that_were_given_in_edit_mode(self):
        _obj, body = self.bound()
        both = {"rig": RIG, "name": "Body"}
        click(body)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.object.vertex_group_remove_from(use_all_groups=True)
        self.assertEqual(rig_rules.follows_rig(bpy.context, **both), (False, "8 points of 8 follow no bone"))
        body.vertex_groups.active = body.vertex_groups["Hips"]
        bpy.context.scene.tool_settings.vertex_group_weight = 1
        bpy.ops.object.vertex_group_assign()
        box = {"low": [-9, -9, -9], "high": [9, 9, 9]}
        for rule, options in (("follows_rig", {}), ("weights_add_up", {}), ("bones_per_point", {"most": 1}), ("region_follows", {"bone": "Hips", **box}), ("below_follows", {"bone": "Hips"})):
            result = rig_rules.RIG_RULES[rule](bpy.context, **both, **options)
            # The root of the hips is above the lower points, in the middle, so it has no side of the body.
            self.assertEqual(result[0], rule != "below_follows", (rule, result))
        bpy.ops.object.mode_set(mode="OBJECT")

    def test_only_modifiers(self):
        _obj, body = self.bound()
        self.check("only_modifiers", name="Body", types=["ARMATURE"])
        body.modifiers.new("Mirror", "MIRROR")
        body.modifiers.new("Smooth by Angle", "WEIGHTED_NORMAL")
        self.check("only_modifiers", '"Body" still has "Mirror"', name="Body", types=["ARMATURE"])
        body.modifiers.remove(body.modifiers["Mirror"])
        self.check("only_modifiers", name="Body", types=["ARMATURE"])
        # Shade Auto Smooth in a Japanese Blender: only the node group keeps its English name.
        nodes = body.modifiers.new("角度でスムーズ", "NODES")
        self.check("only_modifiers", '"Body" still has "角度でスムーズ"', name="Body", types=["ARMATURE"])
        nodes.node_group = bpy.data.node_groups.new("Smooth by Angle", "GeometryNodeTree")
        self.check("only_modifiers", name="Body", types=["ARMATURE"])

    def test_bones_per_point_and_sums(self):
        _obj, body = self.bound()
        for vert in body.data.vertices:
            for group in body.vertex_groups:
                group.remove([vert.index])
            body.vertex_groups["Hips"].add([vert.index], 1, "REPLACE")
        both = {"rig": RIG, "name": "Body"}
        self.check("weights_add_up", **both)
        self.weigh(body, Hips=0.5, Leg_L=0.25, Leg_R=0.25)
        self.check("weights_add_up", **both)
        self.check("bones_per_point", **both)
        self.check("bones_per_point", "1 point follows more than 2 bones, the most is 3", most=2, **both)
        self.weigh(body, Hips=0.7, Leg_L=0.6)
        self.check("weights_add_up", "The weights of 1 point do not add up to 1, one has 1.30", **both)
        body.vertex_groups.clear()
        for rule in ("weights_add_up", "bones_per_point"):
            self.check(rule, 'No point of "Body" follows a bone of "Rig"', **both)

    def constrain(self, obj, bone, kind, **settings):
        limit = obj.pose.bones[bone].constraints.new(kind)
        for name, value in settings.items():
            setattr(limit, name, value)
        bpy.context.view_layer.update()
        return limit

    def test_free_controls(self):
        obj = rig()
        self.check("free_controls", 'Deform is still on for "Hips"', rig=RIG, bones=["Hips"])
        obj.data.bones["Hips"].use_deform = False
        self.check("free_controls", rig=RIG, bones=["Hips"])
        self.check("free_controls", '"Leg.L" hangs on "Hips", needs no parent', rig=RIG, bones=["Leg.L"])
        self.check("free_controls", 'There is no bone named "Look"', rig=RIG, bones=["Look"])

    def test_looks_at(self):
        obj = rig()
        aim = {"rig": RIG, "bone": "Leg.L", "target": "Leg.R", "front": [0, 0, -1]}
        self.check("bone_looks_at", '"Leg.L" has no Damped Track constraint', **aim)
        track = self.constrain(obj, "Leg.L", "DAMPED_TRACK", target=obj, subtarget="Hips", track_axis="TRACK_Y")
        self.check("bone_looks_at", 'The Damped Track of "Leg.L" has "Hips" as its target, needs "Leg.R"', **aim)
        track.subtarget, track.target = "Leg.R", None
        self.check("bone_looks_at", 'The Damped Track of "Leg.L" has nothing as its target, needs "Rig" and then the bone "Leg.R"', **aim)
        track.target = obj
        self.check("bone_looks_at", **aim)
        track.influence = 0.5
        self.check("bone_looks_at", "The Influence of Damped Track", **aim)
        track.influence, track.track_axis = 1, "TRACK_X"
        self.check("bone_looks_at", 'The front of "Leg.L" looks 90 degrees past "Leg.R"', **aim)
        track.mute = True
        self.check("bone_looks_at", 'The Damped Track of "Leg.L" is switched off', **aim)
        track.mute, obj.data.pose_position = False, "REST"
        self.check("bone_looks_at", '"Rig" shows its rest position', **aim)

    def test_the_constraint_that_works_counts(self):
        obj = rig()
        aim = {"rig": RIG, "bone": "Leg.L", "target": "Leg.R", "front": [0, 0, -1]}
        first = self.constrain(obj, "Leg.L", "DAMPED_TRACK", target=obj, subtarget="Leg.R", track_axis="TRACK_X")
        first.mute = True
        self.constrain(obj, "Leg.L", "DAMPED_TRACK", target=obj, subtarget="Leg.R", track_axis="TRACK_Y")
        self.check("bone_looks_at", **aim)

    def test_copies(self):
        obj = rig()
        pair = {"rig": RIG, "bone": "Leg.L", "source": "Leg.R"}
        self.check("bone_copies", '"Leg.L" has no Copy Rotation constraint', **pair)
        copy = self.constrain(obj, "Leg.L", "COPY_ROTATION", target=obj, subtarget="Leg.R")
        self.check("bone_copies", "Target and Owner of the Copy Rotation", **pair)
        copy.target_space = copy.owner_space = "LOCAL"
        self.check("bone_copies", **pair)
        copy.invert_y = True
        self.check("bone_copies", 'The Copy Rotation of "Leg.L" leaves out an axis or inverts one', **pair)

    def test_copies_in_world_space(self):
        obj = rig()
        copy = self.constrain(obj, "Leg.L", "COPY_ROTATION", target=obj, subtarget="Leg.R")
        pair = {"rig": RIG, "bone": "Leg.L", "source": "Leg.R", "space": "WORLD"}
        self.check("bone_copies", **pair)
        copy.owner_space = "LOCAL"
        self.check("bone_copies", 'Owner of the Copy Rotation on "Leg.L" must be World Space', **pair)

    def leg(self):
        """A leg of two bones with a small bend to the front, a handle at its end and a pole in front of it."""
        armature = bpy.data.armatures.new(RIG)
        obj = bpy.data.objects.new(RIG, armature)
        bpy.context.scene.collection.objects.link(obj)
        click(obj)
        bpy.ops.object.mode_set(mode="EDIT")
        for name, head, tail, parent in (("Up", (0, 0, 1), (0, -0.02, 0.5), None), ("Low", (0, -0.02, 0.5), (0, 0, 0.1), "Up"), ("Hold", (0, 0, 0.1), (0, 0.2, 0.1), None), ("Pole", (0, -0.6, 0.5), (0, -0.7, 0.5), None)):
            bone = armature.edit_bones.new(name)
            bone.head, bone.tail = head, tail
            bone.parent = armature.edit_bones[parent] if parent else None
            bone.use_connect = bool(parent)
        bpy.ops.object.mode_set(mode="OBJECT")
        return obj

    def test_ik(self):
        obj = self.leg()
        leg = {"rig": RIG, "bone": "Low", "target": "Hold", "pole": "Pole"}
        self.check("bone_has_ik", '"Low" has no Inverse Kinematics constraint', **leg)
        reach = self.constrain(obj, "Low", "IK", target=obj, subtarget="Hold")
        self.check("bone_has_ik", 'Chain Length of the Inverse Kinematics on "Low" is 0, needs 2', **leg)
        reach.chain_count = 2
        self.check("bone_has_ik", 'The Pole Target of the Inverse Kinematics on "Low" is not "Pole"', **leg)
        reach.pole_target, reach.pole_subtarget = obj, "Pole"
        angles = {}
        for angle in (0, 90, 180, -90):
            reach.pole_angle = math.radians(angle)
            bpy.context.view_layer.update()
            angles[angle], detail = rig_rules.bone_has_ik(bpy.context, **leg)
            if not angles[angle]:
                self.assertRegex(detail, r'The joint above "Low" points (90|180) degrees past "Pole"')
        self.assertEqual(sum(angles.values()), 1, angles)
        reach.pole_angle = math.radians(next(angle for angle, right in angles.items() if right))
        obj.pose.bones["Hold"].location.y = 2
        self.check("bone_has_ik", '"Low" ends ', **leg)
        obj.data.pose_position = "REST"
        self.check("bone_has_ik", '"Rig" shows its rest position', **leg)

    def test_moved(self):
        obj = rig()
        down = {"rig": RIG, "bone": "Hips", "direction": [0, 0, -2], "least": 0.1}
        self.check("bone_moved", '"Hips" is moved by 0.00 m, needs 0.1 m or more', **down)
        obj.pose.bones["Hips"].location.y = -0.15  # along the bone
        bpy.context.view_layer.update()
        self.check("bone_moved", **down)
        obj.pose.bones["Hips"].location.y = 0.15
        bpy.context.view_layer.update()
        self.check("bone_moved", '"Hips" is moved by 0.00 m', **down)

    def test_not_moved_off_the_body(self):
        obj = rig()
        legs = {"rig": RIG, "bones": ["Leg.L", "Leg.R"]}
        self.assertFalse(obj.data.bones["Leg.L"].use_connect)
        self.check("bones_in_place", **legs)
        obj.pose.bones["Hips"].location.y = -0.15  # the legs go with the hips
        obj.pose.bones["Leg.R"].rotation_quaternion = (0.9, 0.4, 0, 0)
        obj.pose.bones["Leg.R"].location.x = 0.01
        bpy.context.view_layer.update()
        self.check("bones_in_place", **legs)
        obj.pose.bones["Leg.L"].location.x = 0.15
        bpy.context.view_layer.update()
        self.check("bones_in_place", '"Leg.L" was moved by 0.15 m, away from the body', **legs)
        obj.pose.bones["Leg.R"].location.x = 0.2
        self.check("bones_in_place", '"Leg.L", "Leg.R" were moved by 0.20 m, away from the body', **legs)

    def test_one_in_front_of_the_other(self):
        obj = rig()
        feet = {"rig": RIG, "bones": ["Leg.L", "Leg.R"], "least": 0.2}
        self.check("bones_front_back", '"Leg.L" and "Leg.R" are 0.00 m apart from front to back, needs 0.2 m or more', **feet)
        for bone, way, wrong in (("Leg.L", 1, None), ("Leg.R", -1, None), ("Leg.R", 1, '"Leg.L" and "Leg.R" are 0.00 m apart')):
            pose = obj.pose.bones[bone]
            pose.matrix = Matrix.Translation((0, 0.3 * way, 0)) @ pose.bone.matrix_local
            bpy.context.view_layer.update()
            self.check("bones_front_back", wrong, **feet)
        obj.data.pose_position = "REST"
        self.check("bones_front_back", '"Rig" shows its rest position', **feet)

    def test_joints(self):
        obj = rig()
        places = {name: list(obj.data.bones[name].head_local) for name in ("Hips", "Leg.L")}
        self.check("joints_at", rig=RIG, places=places)
        obj.pose.bones["Leg.L"].location.y = 1  # a pose does not count
        bpy.context.view_layer.update()
        self.check("joints_at", rig=RIG, places=places)
        places["Leg.L"][0] += 0.2
        self.check("joints_at", '1 of 2 joints are not in their place, "Leg.L" is 0.20 m off', rig=RIG, places=places)
        self.check("joints_at", 'There is no bone named "Missing"', rig=RIG, places={"Missing": [0, 0, 0]})

    def test_joints_go_with_the_armature(self):
        obj = rig()
        places = {name: list(obj.data.bones[name].head_local) for name in ("Hips", "Leg.L")}
        obj.location, obj.rotation_euler.z = (2, 1, 0), 1
        bpy.context.view_layer.update()
        self.check("joints_at", rig=RIG, places=places)

    def test_limited(self):
        obj = rig()
        knee = {"rig": RIG, "bone": "Leg.L", "axis": "X", "low": [0, 5], "high": [150, 150]}
        self.check("bone_limited", '"Leg.L" has no Limit Rotation constraint', **knee)
        limit = self.constrain(obj, "Leg.L", "LIMIT_ROTATION", max_x=math.radians(150))
        self.check("bone_limited", "Limit X is off", **knee)
        limit.use_limit_x = True
        self.check("bone_limited", "Owner of the Limit Rotation", **knee)
        limit.owner_space = "LOCAL"
        self.check("bone_limited", **knee)
        limit.max_x = math.radians(90)
        self.check("bone_limited", 'Max of Limit X on "Leg.L" is 90 degrees, needs 150', **knee)
        limit.min_x = math.radians(-20)
        self.check("bone_limited", 'Min of Limit X on "Leg.L" is -20 degrees, needs 0 to 5', **knee)

    def test_the_limit_of_this_axis_counts(self):
        obj = rig()
        self.constrain(obj, "Leg.L", "LIMIT_ROTATION", use_limit_y=True, owner_space="LOCAL")
        self.constrain(obj, "Leg.L", "LIMIT_ROTATION", use_limit_x=True, owner_space="LOCAL", max_x=math.radians(150))
        self.check("bone_limited", rig=RIG, bone="Leg.L", axis="X", low=[0, 5], high=[150, 150])

    def test_exactly_the_number_in_the_text_is_enough(self):
        obj, ball = rig(), block((0.1, 0.1, 0.1), (0.3, 0, 0.5), "Ball")
        obj.location = (0.7, 0.3, 0)
        click(obj)
        bpy.ops.object.mode_set(mode="POSE")
        for bone in obj.data.bones:
            obj.pose.bones[bone.name].select = bone.name == "Leg.L"
        for axis in "XYZ":
            obj.pose.bones["Leg.L"].rotation_quaternion = (1, 0, 0, 0)
            bpy.ops.transform.rotate(value=math.radians(10), orient_axis=axis)
            self.assertEqual(rig_rules.bones_posed(bpy.context, RIG, 1), rig_rules.OK, axis)
        obj.pose.bones["Leg.L"].rotation_quaternion = (math.cos(math.radians(4.9)), math.sin(math.radians(4.9)), 0, 0)
        self.assertFalse(rig_rules.bones_posed(bpy.context, RIG, 1)[0])
        obj.pose.bones["Leg.L"].rotation_quaternion = (1, 0, 0, 0)
        bpy.ops.object.mode_set(mode="OBJECT")
        # The ball begins 5 cm beside the bone.
        bpy.context.view_layer.update()
        ball.parent, ball.parent_type, ball.parent_bone = obj, "BONE", "Leg.L"
        for shift in (0, 0.1, 0.7, 1.3):
            obj.location.x = shift
            bpy.context.view_layer.update()
            ball.matrix_world = obj.matrix_world @ Matrix.Translation((0.3, 0, 0.5)) @ Matrix.Scale(0.1, 4)
            bpy.context.view_layer.update()
            self.check("hangs_on_bone", rig=RIG, name="Ball", bone="Leg.L", within=0.05)

    def test_an_armature_without_a_size_gives_a_reason(self):
        obj, _body = self.bound()
        self.constrain(obj, "Leg.L", "DAMPED_TRACK", target=obj, subtarget="Leg.R", track_axis="TRACK_Y")
        both = {"rig": RIG, "name": "Body"}
        asks = {"bone_looks_at": {"rig": RIG, "bone": "Leg.L", "target": "Leg.R", "front": [0, 0, -1]}, "below_follows": {**both, "bone": "Leg.L"}, "none_above_follow": {**both, "bones": ["Leg.L"], "above": "Hips"}, "bones_inside": both}
        asks["region_follows"] = {**both, "bone": "Hips", "low": [-9, -9, -9], "high": [9, 9, 9]}
        for scale in ((0, 0, 0), (1, 1, 0)):
            obj.scale = scale
            bpy.context.view_layer.update()
            for rule, options in asks.items():
                self.check(rule, 'The scale of "Rig" is 0, so it has no size', **options)
        obj.scale, obj.location.x = (1, 1, 1), 1e20
        bpy.context.view_layer.update()
        for rule, options in asks.items():
            self.check(rule, '"Rig" is much too far away to measure it', **options)

    def test_posed(self):
        obj = rig()
        self.check("bones_posed", "No bones are turned by 10 degrees or more, needs 1", rig=RIG, count=1)
        obj.pose.bones["Leg.L"].rotation_mode = "XYZ"
        obj.pose.bones["Leg.L"].rotation_euler.x = 0.5
        obj.pose.bones["Leg.R"].rotation_quaternion = (0.999, 0.04, 0, 0)
        bpy.context.view_layer.update()
        self.check("bones_posed", rig=RIG, count=1)
        self.check("bones_posed", "1 bone is turned by 10 degrees or more, needs 2", rig=RIG, count=2)
        self.check("bones_posed", rig=RIG, count=1, bones=["Leg.L"])
        self.check("bones_posed", '"Leg.R" is not turned by 10 degrees or more', rig=RIG, count=1, bones=["Leg.L", "Leg.R"])
        obj.data.pose_position = "REST"
        self.check("bones_posed", '"Rig" shows its rest position', rig=RIG, count=1)

    def test_no_hint_without_an_armature(self):
        check = {"rule": "bones_exist", "label": "Bones", "rig": RIG, "bones": ["Hips"], "hint": "Rename it."}
        self.assertEqual(checker.run_checks(bpy.context, {"checks": [check]})[0]["hint"], "")
        rig({"Hips": None})
        self.assertEqual(checker.run_checks(bpy.context, {"checks": [check]})[0]["hint"], "Rename it.")


if __name__ == "__main__":
    unittest.main()
