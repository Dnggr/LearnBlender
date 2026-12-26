"""Bones made, picked and turned as the learner does it, and a walk through the steps of a lesson.

The shapes of a rig lesson are built with `rigging.py`, each from nothing. A `Walk` does what the steps say, one after
another on one scene, with Blender's own tools, and proves that every step leaves the picture that the page shows:
the same mode, the same selection, the same panel, and the body, the bones and the weapons in the same places.
"""

import math

import bpy
from mathutils import Vector

import common
import facts
import panels
import rigging

WHOLE = ("select", "select_head", "select_tail")
AXES = {"X": (True, False, False), "Y": (False, True, False), "Z": (False, False, True)}
MODES = {"OBJECT": "object", "EDIT": "edit", "POSE": "pose", "WEIGHT_PAINT": "weight"}


# The ends of the bones as the lessons say them: places in the fighter of the steps with two decimals, the elbow and the
# knee still straight. Of the left side and the middle only, because Symmetrize makes the rest.
TIPS = {
    "Hips": (0, 0, 1.08), "Spine": (0, 0, 1.24), "Chest": (0, 0, 1.44), "Neck": (0, 0, 1.54), "Head": (0, 0, 1.75),
    "Shoulder.L": (0.22, 0, 1.42), "Upper Arm.L": (0.44, 0, 1.24), "Lower Arm.L": (0.61, 0, 1.1), "Hand.L": (0.75, 0, 0.98),
    "Upper Leg.L": (0.09, 0, 0.52), "Lower Leg.L": (0.09, 0, 0.12), "Foot.L": (0.11, -0.17, 0.03),
    "Flame": (0, 0.09, 1.93),
}
ROOTS = {"Hips": (0, 0, 0.95), "Upper Leg.L": (0.09, 0, 0.9)}
KNEE, ELBOW = -0.02, 0.02
ARM = [f"{name}.L" for name in rigging.ARM]
LEG = [f"{name}.L" for name in rigging.LEG]


def typed(knee=True, elbow=True) -> dict:
    """Both ends of every bone, by name, as `rigging.add_rig` takes them."""
    tips = {name: Vector(tip) for name, tip in TIPS.items()}
    tips["Upper Leg.L"].y = KNEE if knee else 0
    tips["Upper Arm.L"].y = ELBOW if elbow else 0
    ends = {name: (Vector(ROOTS[name]) if name in ROOTS else tips[rigging.PARENTS[name]].copy(), tip) for name, tip in tips.items()}
    mirrored = {name[:-1] + "R": tuple(Vector((-end.x, end.y, end.z)) for end in pair) for name, pair in ends.items() if name.endswith(".L")}
    return {name: {**ends, **mirrored}[name] for name in rigging.PARENTS}


def said(place) -> str:
    """Three numbers as a step says them: "0.44, 0 and 1.24"."""
    return "{:g}, {:g} and {:g}".format(*place)


def along(axis: str, value: float) -> Vector:
    return Vector([value if on else 0 for on in AXES[axis]])


def tab(mode: str):
    """Tab or Ctrl + Tab, for the active object."""
    bpy.ops.object.mode_set(mode=mode)


# Edit Mode.


def _click(rig, names: tuple, parts: tuple):
    bones = rig.data.edit_bones
    # Making a bone active selects it here, so that comes first.
    bones.active = bones[names[-1]]
    bpy.ops.armature.select_all(action="DESELECT")
    for name in names:
        for part in parts:
            setattr(bones[name], part, True)
    # Two bones that touch have one ball there. Blender keeps it on both.
    for bone in bones:
        if bone.use_connect:
            if bone.name in names and "select_head" in parts:
                bone.parent.select_tail = True
            bone.select_head = bone.parent.select_tail
    for bone in bones:
        bone.select = bone.select_head and bone.select_tail


def click_tip(rig, bone: str):
    """A click on the ball at the thin end. Only the ball is selected then, and not the bone."""
    _click(rig, (bone,), ("select_tail",))


def click_root(rig, bone: str):
    """A click on the ball at the thick end."""
    _click(rig, (bone,), ("select_head",))


def click_bone(rig, *names: str):
    """A click on the middle of a bone, and on more of them with Shift. Both its balls are selected too."""
    _click(rig, names, WHOLE)


def grab(axis: str, value: float):
    """G, an axis, a number and Enter."""
    bpy.ops.transform.translate(value=along(axis, value), orient_type="GLOBAL", constraint_axis=AXES[axis])


def extrude(rig, by, name: str | None = None) -> str:
    """E and a place or an axis with a number. The new bone is the active one, so F2 names it at once."""
    bpy.ops.armature.extrude_move(TRANSFORM_OT_translate={"value": Vector(by)})
    return rename(rig, name) if name else rig.data.edit_bones.active.name


def rename(rig, name: str) -> str:
    """F2: it names the active bone."""
    rig.data.edit_bones.active.name = name
    if rig.data.edit_bones.active.name != name:
        common.fail(f"there was a bone named {name} already")
    return name


def type_ends(rig, head=None, tail=None):
    """Numbers in the fields Head and Tail of the Item tab. They belong to the active bone."""
    bone = rig.data.edit_bones.active
    if head is not None:
        bone.head = head
    if tail is not None:
        bone.tail = tail


# Object Mode and Pose Mode.


def add_with_shift(obj):
    """A click with Shift in Object Mode: the object joins the selection and is the active one."""
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def pick_pose(rig, *names: str):
    """A click on a bone, and on more of them with Shift. The last one is active."""
    for bone in rig.pose.bones:
        bone.select = bone.name in names
    rig.data.bones.active = rig.data.bones[names[-1]]


def turn(axis: str, degrees: float):
    """R, an axis, a number and Enter, for what is selected."""
    bpy.ops.transform.rotate(value=math.radians(degrees), orient_axis=axis, orient_type="GLOBAL", constraint_axis=AXES[axis])


# The walk.


def _armature(rig: str):
    """The armature with this name, or the only one, before the learner gives it a name."""
    return bpy.data.objects.get(rig) or next((obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"), None)


def _picture(bodies: list, rig: str) -> dict:
    """Where every point of the meshes and both ends of every bone are, as the page draws them."""
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    found = {}
    for name in bodies:
        obj = bpy.data.objects[name].evaluated_get(graph)
        found[name] = [obj.matrix_world @ vert.co for vert in obj.data.vertices]
    armature = _armature(rig)
    for bone in armature.pose.bones if armature else ():
        found[bone.name] = [armature.matrix_world @ bone.head, armature.matrix_world @ bone.tail]
    return found


def selected_bones(rig, roots=()) -> list[str]:
    """The groups of build.json that are selected in Edit, Pose or Weight Paint Mode. `roots` are the bones that have a ball at the root."""
    if rig.mode == "EDIT":
        parts = [(bone.name, bone.select, bone.select_tail, bone.select_head and not bone.use_connect) for bone in rig.data.edit_bones]
    else:
        parts = [(bone.name, bone.select, bone.select, bone.select) for bone in rig.pose.bones]
    return sorted(
        name
        for bone, whole, tip, root in parts
        for name, on in ((rigging.slug(bone), whole), (f"{rigging.slug(bone)}_tip", tip), (f"{rigging.slug(bone)}_root", root and bone in roots))
        if on
    )


class Walk:
    """Follows the steps of a lesson on one scene.

    `stages` makes the scene of each shape, as `export_rig` gets them. `objects` maps a group of the page to the name of
    a mesh, the body first. `roots` are the bones that the page draws with a ball at the root too. `new` maps
    the name that Blender gives a new bone to the one that the page draws it as from the start.
    `weights` maps a shape to the bone whose weights it shows. `controls` are the bones of a rig of Rigify that the page draws.
    """

    def __init__(self, lesson: dict, stages: dict, objects: dict, rig="Rig", roots=(rigging.HIPS, *rigging.LOOSE, *rigging.HANDLES), new=None, weights=None, controls=()):
        self.lesson, self.objects, self.rig, self.roots, self.new, self.weights = lesson, objects, rig, roots, new or {}, weights or {}
        self.controls = controls
        self.pictures, self.colors = {}, {}
        for shape in dict.fromkeys(step["model"] for step in lesson["steps"]):
            common.reset_scene()
            stages[shape]()
            self.pictures[shape] = _picture(list(objects.values()), rig)
            if shape in self.weights:
                self.colors[shape] = rigging._weights(bpy.data.objects[next(iter(objects.values()))], self.weights[shape])
        self.at, self.wrong, self.off = 0, [], 0.0
        common.reset_scene()

    def step(self, *words: str, near=0.002):
        """The next step is done. Its text must hold each of `words`: the numbers and names that were used.

        `near` is how far off the picture may be, in meters: more where the learner goes by eye.
        """
        step = self.lesson["steps"][self.at]
        self.at += 1
        self._compare(step, "text", [word for word in words if word not in step["text"]], [])
        mode = MODES[bpy.context.object.mode if bpy.context.object else "OBJECT"]
        self._compare(step, "mode", mode, step["mode"])
        armature = _armature(self.rig)
        if mode == "object":
            names = {name: group for group, name in {**self.objects, "rig": armature.name if armature else self.rig}.items()}
            self._compare(step, "select", sorted(names.get(obj.name, obj.name) for obj in bpy.context.selected_objects), sorted(step.get("select", [])))
            active = bpy.context.object
            self._compare(step, "active", names.get(active.name) if active and active.select_get() else None, step.get("active"))
        else:
            self._compare(step, "select", self._bones(armature), sorted(step.get("select", [])))
        if mode == "weight":
            # Weight Paint colors the body for the active group of points. build.json has two decimals of a weight.
            body, shown = bpy.context.object, self.colors[step["model"]]
            self._compare(step, "bone of the colors", body.vertex_groups.active.name, self.weights[step["model"]])
            seen = rigging._weights(body, body.vertex_groups.active.name)
            self._compare(step, "colors", [point for point in range(len(body.data.vertices)) if abs(seen.get(point, 0) - shown.get(point, 0)) > 0.01], [])
        panels.assert_panel(step, f"step {step['id']}")
        editing = mode == "edit"
        if editing:
            # Blender hands the bones over when it leaves Edit Mode.
            tab("OBJECT")
        found, wanted = {self.new.get(name, name): places for name, places in _picture(list(self.objects.values()), self.rig).items()}, self.pictures[step["model"]]
        if editing:
            tab("EDIT")
        if set(found) != set(wanted):
            self._compare(step, "bones", sorted(set(found) - set(wanted)), sorted(set(wanted) - set(found)))
            return
        far = {name: max((one - other).length for one, other in zip(found[name], wanted[name])) for name in found}
        if near <= 0.002:
            self.off = max(self.off, *far.values())
        self._compare(step, "places", {name: round(value, 4) for name, value in far.items() if value > near}, {})

    def _bones(self, armature) -> list[str]:
        if armature.mode == "POSE" and self.controls:
            return sorted(f"ctrl_{rigging.slug(bone.name)}" for bone in armature.pose.bones if bone.select and bone.name in self.controls)
        names = {rigging.slug(old): rigging.slug(name) for old, name in self.new.items()}
        found = selected_bones(armature, (*self.roots, *self.new))
        return sorted(next((name + group[len(old):] for old, name in names.items() if group in (old, f"{old}_tip", f"{old}_root")), group) for group in found)

    def _compare(self, step: dict, what: str, found, wanted):
        if found != wanted:
            self.wrong.append(f"{step['id']} {what}: Blender has {found}, the page {wanted}")

    def end(self) -> str:
        if self.at != len(self.lesson["steps"]):
            self.wrong.append(f"{self.at} steps were done, and the lesson has {len(self.lesson['steps'])}")
        if self.wrong:
            common.fail("the steps and the page differ\n  " + "\n  ".join(self.wrong))
        return f"all {self.at} steps, done with Blender's own tools, leave what the page shows, at most {self.off * 1000:.1f} mm away where they give numbers"
