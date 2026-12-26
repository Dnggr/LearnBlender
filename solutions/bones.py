"""Bones made, picked and turned as the learner does it, and a walk through the steps of a lesson.

The shapes of a rig lesson are built with `rigging.py`, each from nothing. A `Walk` does what the steps say, one after
another on one scene, with Blender's own tools, and proves that every step leaves the picture that the page shows:
the same mode, the same selection, the same panel, and the body, the bones and the weapons in the same places.
"""

import math
import re

import bpy
from mathutils import Vector

import common
import facts
import panels
import rigging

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


def click_tip(rig, bone: str):
    """A click on the ball at the thin end. Only the ball is selected then, and not the bone."""
    rigging.click_bone(rig, bone, part="tip")


def click_root(rig, bone: str):
    """A click on the ball at the thick end."""
    rigging.click_bone(rig, bone, part="root")


def click_bone(rig, *names: str):
    """A click on the middle of a bone, and on more of them with Shift. In Edit Mode the balls at its ends are selected too."""
    rigging.pick(rig, *names)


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


def click(obj, shift=False):
    """A click on an object in Object Mode. With Shift it joins the selection, and it is the active one after both."""
    rigging.CLICKS.append({"name": obj.name, "part": "object", "shift": shift})
    if not shift:
        facts.click(obj)
    elif obj.select_get() and bpy.context.view_layer.objects.active == obj:
        obj.select_set(False)
    else:
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj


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


# What a step says about clicks.

# Where a step names a joint, the ball that is there.
JOINTS = {"knee": "Upper Leg.L", "elbow": "Upper Arm.L"}
# What the texts call an object in Object Mode. "a bone" is a click on the rig there.
OBJECTS = {"the body of the fighter": "Fighter", "the body": "Fighter", "the sword": "Sword", "the shield": "Shield", "a bone": None, "a handle of the rig": None, "a handle": None, "one of the handles": None}


def said_clicks(text: str, names: list, places: dict) -> list[dict]:
    """The clicks on bones and objects in the text of a step, as `rigging.CLICKS` has them. A name of None is "it": the active bone, or in Object Mode the rig.

    `places` maps other words for a bone to its name, such as "the box around the belly".
    """
    one = "|".join(re.escape(name) for name in sorted(names, key=len, reverse=True))
    end = r"(?!\w|\.\w)"
    thing = "|".join((
        rf"(?:the middle of the lowest bone, |only |the tip of |the middle of )?(?P<bone>{one}){end}",
        rf"the (?P<side>upper|lower) ball of (?P<sided>{one}){end}", r"(?:its|the) (?P<own>upper|lower) ball(?! of)",
        rf"the ball at the tip of (?P<tip>{one}){end}", rf"the ball (?:in|at|of) the (?:left )?(?P<joint>{'|'.join(JOINTS)})\b",
        r"(?P<it>its middle|the middle of the (?:new )?bone)\b", rf"(?P<place>{'|'.join(map(re.escape, places)) or '(?!)'})",
        rf"(?:only )?(?P<object>{'|'.join(OBJECTS)})\b",
    ))
    # "Click A. Hold Shift and click B, C and D": each of them with Shift.
    phrase = re.compile(rf"(?P<shift>[Hh]old Shift,? and )?\b[Cc]lick (?:{thing})|(?P<short>{one}): (?=[GR], )")
    more = re.compile(rf"(?:, | and )({one}){end}")
    found = []
    for match in phrase.finditer(text):
        shift, said = match["shift"] is not None, match.groupdict()
        name = next((said[key] for key in ("bone", "sided", "tip", "short") if said[key]), None)
        if said["object"]:
            found.append({"name": OBJECTS[said["object"]], "part": "object", "shift": shift})
        elif said["side"] or said["own"]:
            found.append({"name": name, "part": "ball", "side": said["side"] or said["own"], "shift": shift})
        elif said["tip"] or said["joint"]:
            found.append({"name": name or JOINTS[said["joint"]], "part": "tip", "shift": shift})
        else:
            found.append({"name": name or places.get(said["place"]), "part": "bone", "shift": shift})
        at = match.end()
        while said["bone"] and (follow := more.match(text, at)):
            found.append({"name": follow[1], "part": "bone", "shift": shift})
            at = follow.end()
    # "The middle of the number beside X" is a field of a panel.
    known = len(re.findall(r"\bclick (?!the middle of (?:the|each) number)(?:it\b|[^.,]*\b(?:ball|middle|bone|handle|tip)\b)", text, re.IGNORECASE))
    if known > len(found):
        common.fail(f"the script can't read each click in: {text}")
    return found


def same_clicks(made: list, said: list, rig: str) -> bool:
    """Whether the clicks that were made are those of a text."""
    def fits(one, word):
        if one["shift"] != word["shift"]:
            return False
        if word["part"] == "object":
            return one["part"] == "object" and one["name"] == (word["name"] or rig)
        if one["name"] != (word["name"] or one.get("was")):
            return False
        return one.get("side") == word["side"] if word["part"] == "ball" else one["part"] == word["part"]
    return len(made) == len(said) and all(map(fits, made, said))


class Walk:
    """Follows the steps of a lesson on one scene, and proves that the text of each has the clicks that were made in it.

    `stages` makes the scene of each shape, as `export_rig` gets them. `objects` maps a group of the page to the name of
    a mesh, the body first. `loose` are the bones that the page draws with a ball at the root too. `new` maps
    the name that Blender gives a new bone to the one that the page draws it as from the start.
    `weights` maps a shape to the bone whose weights it shows. `controls` are the bones of a rig of Rigify that the page draws.
    `places` maps words for a bone in the text to its name.
    """

    def __init__(self, lesson: dict, stages: dict, objects: dict, rig="Rig", loose=(rigging.HIPS, *rigging.LOOSE, *rigging.HANDLES), new=None, weights=None, controls=(), places=None):
        self.lesson, self.objects, self.rig, self.new, self.weights = lesson, objects, rig, new or {}, weights or {}
        self.controls, self.places = controls, places or {}
        self.pictures, self.colors, self.balls = {}, {}, {}
        for shape in dict.fromkeys(step["model"] for step in lesson["steps"]):
            common.reset_scene()
            stages[shape]()
            self.pictures[shape] = _picture(list(objects.values()), rig)
            armature = _armature(rig)
            # A finished rig of Rigify has controls in the place of bones.
            self.balls[shape] = {} if controls and armature and armature.name == rig else rigging.root_balls(armature, armature.data.bones.keys() if armature else [], loose)
            if shape in self.weights:
                self.colors[shape] = rigging._weights(bpy.data.objects[next(iter(objects.values()))], self.weights[shape])
        self.at, self.wrong, self.off = 0, [], 0.0
        common.reset_scene()
        rigging.CLICKS.clear()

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
        names = [bone.name for obj in bpy.context.scene.objects if obj.type == "ARMATURE" for bone in obj.data.bones]
        names += [name for name in self.pictures[step["model"]] if name not in self.objects.values()]
        made, said = list(rigging.CLICKS), said_clicks(step["text"], names, self.places)
        rigging.CLICKS.clear()
        if not same_clicks(made, said, armature.name if armature else self.rig):
            self._compare(step, "clicks", made, said)
        if mode == "object":
            names = {name: group for group, name in {**self.objects, "rig": armature.name if armature else self.rig}.items()}
            self._compare(step, "select", sorted(names.get(obj.name, obj.name) for obj in bpy.context.selected_objects), sorted(step.get("select", [])))
            active = bpy.context.object
            self._compare(step, "active", names.get(active.name) if active and active.select_get() else None, step.get("active"))
        else:
            self._compare(step, "select", self._bones(armature), rigging.shown_bones(step.get("select", []), self.balls[step["model"]], mode))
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
        found = rigging.selected_bones(armature)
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
