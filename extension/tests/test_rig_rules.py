"""Tests for the rules of level 6: names, parents, mirror images and places of bones."""

import unittest

import bpy
from blearn import checker, rig_rules

import scenes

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

    def test_posed(self):
        obj = rig()
        self.check("bones_posed", "No bones are turned by 10 degrees or more, needs 1", rig=RIG, count=1)
        obj.pose.bones["Leg.L"].rotation_mode = "XYZ"
        obj.pose.bones["Leg.L"].rotation_euler.x = 0.5
        obj.pose.bones["Leg.R"].rotation_quaternion = (0.999, 0.04, 0, 0)
        bpy.context.view_layer.update()
        self.check("bones_posed", rig=RIG, count=1)
        self.check("bones_posed", "1 bone is turned by 10 degrees or more, needs 2", rig=RIG, count=2)
        obj.data.pose_position = "REST"
        self.check("bones_posed", '"Rig" shows its rest position', rig=RIG, count=1)

    def test_no_hint_without_an_armature(self):
        check = {"rule": "bones_exist", "label": "Bones", "rig": RIG, "bones": ["Hips"], "hint": "Rename it."}
        self.assertEqual(checker.run_checks(bpy.context, {"checks": [check]})[0]["hint"], "")
        rig({"Hips": None})
        self.assertEqual(checker.run_checks(bpy.context, {"checks": [check]})[0]["hint"], "Rename it.")


if __name__ == "__main__":
    unittest.main()
