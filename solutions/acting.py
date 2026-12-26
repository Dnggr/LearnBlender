"""The clips of the fighter in lessons 7-05 to 7-08: poses at frames, as the learner sets them in Pose Mode.

A pose is what `rigging.complete` takes: how far some bones move, and how they turn, both in the directions of the world.
The poses of the walk, the attack and the hit are what comes out when the learner types the numbers of the steps, so
WALK, ATTACK and HIT hold those numbers. A pose that was made that way is read from the rig and has the key `bones`.
"""

import json
import re

import bpy

import animating
import common
import facts
import panels
import rigging

CHANNELS = ("location", "rotation_quaternion", "scale")


def pose(rig, moves=(), turns=(), bones=None):
    """A pose from nothing: all bones go to their rest pose first, as with A, Alt + G, Alt + R."""
    for bone in rig.pose.bones:
        bone.location, bone.rotation_quaternion = (bones or {}).get(bone.name, ((0, 0, 0), (1, 0, 0, 0)))
        bone.scale = (1, 1, 1)
    change(rig, moves, turns)


def change(rig, moves=(), turns=()):
    """More of a pose, on top of what is there."""
    for bone, by in moves:
        rigging.move(rig, bone, by)
    for by in turns:
        rigging.turn(rig, *by)


def press_i(rig, frame: int, bones=None):
    """I in Pose Mode, with all bones selected or only some."""
    for bone in bones or rig.pose.bones.keys():
        for channel in CHANNELS:
            rig.pose.bones[bone].keyframe_insert(channel, frame=frame, group=bone)


def copy_keys(rig, frame: int, to: int, bones=None):
    """Shift + D over the Timeline: what was set at one frame comes again at another."""
    for curve in animating.curves_of(rig):
        if bones and not any(curve.data_path.startswith(f'pose.bones["{bone}"]') for bone in bones):
            continue
        if any(round(point.co.x) == frame for point in curve.keyframe_points):
            curve.keyframe_points.insert(to, curve.evaluate(frame))


def new_action(rig, name: str):
    """An empty action with a name. The learner gives the name later, and that ends the same."""
    data = rig.animation_data_create()
    data.action = bpy.data.actions.new(name)
    data.action.use_fake_user = True
    return data.action


def enter_pose_mode(rig):
    """A click on the rig, and Ctrl + Tab."""
    facts.click(rig)
    bpy.ops.object.mode_set(mode="POSE")


def select_all(rig):
    """A in Pose Mode: all bones are selected, and the active one stays the active one."""
    for bone in rig.pose.bones:
        bone.select = True


def type_in(rig, typed):
    """What the learner types with a bone selected: G or R, the axis and a number, or "Alt + G" and "Alt + R"."""
    for bone, key, *numbers in typed:
        if key == "G":
            axis, by = numbers
            rigging.move(rig, bone, [by if axis == name else 0 for name in "XYZ"])
        elif key == "R":
            rigging.turn(rig, bone, *numbers)
        elif key == "Alt + G":
            rig.pose.bones[bone].location = (0, 0, 0)
        else:
            rig.pose.bones[bone].rotation_quaternion = (1, 0, 0, 0)


def make(rig, name: str, clip: tuple, until: str | None = None):
    """Makes a clip in the order of the steps. Each part has the name of its shape, a frame, and what happens there.

    That is a list of what is typed, ("flip", frame) for a pose from another frame that is pasted flipped, or
    ("copy", frame) for a diamond that Shift + D brings here. "I" at the end is A and I. After `until` it stops, so the
    scene is as it is when that step is done.
    """
    new_action(rig, name)
    scene = bpy.context.scene
    for shape, frame, what, *key in clip:
        if what[:1] == ("copy",):
            copy_keys(rig, what[1], frame)
        elif what[:1] == ("flip",):
            scene.frame_set(what[1])
            pose(rig, **mirrored(read_pose(rig)))
            here = read_pose(rig)
            scene.frame_set(frame)
            pose(rig, **here)
        else:
            if scene.frame_current != frame:
                scene.frame_set(frame)
            type_in(rig, what)
        if key:
            press_i(rig, frame)
        if shape == until:
            return


# What each of these words in a step uses of the panel with the action. The panel of the step has a ring around it, and round nothing else.
RINGS = {"tab": "Object", "arrow": "arrow of Animation", "list": "list", "choose": "list", "name": "name", "shield": "shield", "x": "X"}


def follow(rig, text: str, before_x=lambda: None) -> set:
    """Does what the text of a step says, word for word: the frames, the bones, the keys and the numbers. A key or a number that it can't read stops the script.

    It returns what the step uses of the panel with the action. `before_x` is called ahead of the click that takes the action away.
    """
    scene, data, diamond = bpy.context.scene, rig.animation_data_create(), 0
    bones = "|".join(re.escape(name) for name in sorted(rig.pose.bones.keys(), key=len, reverse=True))
    one = rf"(?:{bones})(?!\w|\.\w)"
    known = {
        "frame": r"(?:go to|playhead to) frame (\d+)", "end": r"set End to (\d+)", "mode": r"Ctrl \+ Tab", "rig": "click the rig", "x": r"the X beside the name \w+",
        "bone": rf"(?:hold Shift,? and )?click (?:{one}(?:, | and ))*{one}", "typed": r"\b([GR]), ([XYZ]), (-?[\d.]+) and Enter", "clear": r"Alt \+ ([GR])", "all": r"press A\b",
        "paste": r"Shift \+ Ctrl \+ V", "copy": r"Ctrl \+ C", "save": r"\b(?:press|then|and) I\b", "diamond": r"diamond at frame (\d+)", "double": r"Shift \+ D[.,]? type (\d+)",
        "name": r"click [^.]*\bname\b[^.]*type (\w+) and press Enter", "shield": "click the (?:small )?shield", "choose": r"choose (Walk|Attack|Idle|RigAction)\b", "purge": "Purge Unused Data",
        "tab": "Object tab", "arrow": "open the panel Animation|click the small arrow in front of its name", "list": r"the icon on the left of the name \w+|open the list with the clips",
    }
    read = "|".join(f"(?P<{name}>{form})" for name, form in known.items())
    left = re.search(r"[^.]*(\band Enter\b|(?:Shift|Ctrl|Alt) \+ (?!(?:Ctrl \+ )?S\b)|\bI\b)[^.]*", re.sub(read, "", text, flags=re.IGNORECASE))
    if left:
        common.fail(f"the script can't read all of this step, and left: {left[0].strip()}")
    used = set()
    for match in re.finditer(read, text, re.IGNORECASE):
        used |= {RINGS[match.lastgroup]} if match.lastgroup in RINGS else set()
        said = [part for part in match.groups() if part is not None][1:]
        match match.lastgroup:
            case "frame":
                scene.frame_set(int(said[0]))
            case "end":
                scene.frame_end = int(said[0])
            case "rig":
                facts.click(rig)
            case "mode":
                enter_pose_mode(rig)
            case "x":
                before_x()
                data.action = None
            case "bone":
                for bone in re.findall(one, match[0]):
                    rigging.click_bone(rig, bone, shift=match[0].lower().startswith("hold shift"))
            case "typed":
                (bone,) = (bone.name for bone in rig.pose.bones if bone.select)
                type_in(rig, [(bone, said[0], said[1], float(said[2]))])
            case "clear":
                type_in(rig, [(bone.name, f"Alt + {said[0]}") for bone in rig.pose.bones if bone.select])
            case "all":
                select_all(rig)
            case "save":
                animating.insert_key()
            case "copy" | "paste":
                with facts.in_viewport():
                    bpy.ops.pose.copy() if match.lastgroup == "copy" else bpy.ops.pose.paste(flipped=True)
            case "diamond":
                diamond = int(said[0])
                animating.pick(diamond)
            case "double":
                animating.copy_diamond(diamond, int(said[0]))
            case "name":
                data.action.name = said[0]
            case "shield":
                data.action.use_fake_user = not data.action.use_fake_user
            case "choose":
                data.action = bpy.data.actions[said[0]]
            case "purge":
                bpy.ops.outliner.orphans_purge()
    return used


def selected_wrong(step: dict) -> list[str]:
    """What is selected in Blender and not on the page after a step, or the other way around. The active bone is not on the page."""
    rig, active = bpy.data.objects["Rig"], bpy.context.view_layer.objects.active
    if rig.mode == "POSE":
        balls = rigging.root_balls(rig, rig.data.bones.keys(), (rigging.HIPS, *rigging.LOOSE, *rigging.HANDLES))
        found, wanted = rigging.selected_bones(rig), rigging.shown_bones(step.get("select", []), balls, step["mode"])
    else:
        found = sorted(obj.name.lower() for obj in bpy.context.selected_objects), active.name.lower()
        wanted = sorted(step.get("select", [])), step.get("active")
    mode = {"POSE": "pose", "OBJECT": "object"}[rig.mode]
    return [f"has {theirs} in Blender, and {ours} on the page" for theirs, ours in ((mode, step["mode"]), (found, wanted)) if theirs != ours]


def prove_steps(lesson, done=lambda name: None) -> str:
    """Types what the texts of a lesson say, step by step, and compares the fighter, what is selected, the Timeline and the panel with the action with the page. `done` is for what no text can say to a script."""
    step = animating.Following(lesson, meshes=("Fighter", "Sword", "Shield"))
    clips = json.loads((common.repo_root() / "lessons" / "assets" / lesson["id"] / "build.json").read_text())["clips"]
    wrong = []
    for name, said in step.steps.items():
        panel = said.get("panel", {"tab": None, "rows": []})
        look = lambda: panels.assert_panel(said, name)  # noqa: B023, E731
        used, rings = follow(bpy.data.objects["Rig"], said["text"], look if "before" in panel else lambda: None), panels.rings_of(panel)
        if used != rings:
            common.fail(f"{name} uses {sorted(used)} of the panel with the action, and the page has a ring round {sorted(rings)}")
        done(name)
        wrong += [f"{name} {line}" for line in selected_wrong(said)]
        if "before" not in panel:
            look()
        if "timeline" in said:
            step.at(name)
        if "timeline" in said and "clip" in said:
            action = bpy.data.objects["Rig"].animation_data.action
            keys = sorted({round(key.co.x) for layer in action.layers for strip in layer.strips for bag in strip.channelbags for curve in bag.fcurves for key in curve.keyframe_points})
            if keys != clips[said["clip"]]["keys"]:
                common.fail(f"{name} plays {said['clip']} with keyframes at {clips[said['clip']]['keys']}, and the steps make them at {keys}")
    if wrong:
        common.fail("what is selected differs\n  " + "\n  ".join(wrong))
    shown = sum("panel" in said for said in step.steps.values())
    return f"{step.done()}. In {shown} steps the panel with the action is Blender's"


def read_pose(rig) -> dict:
    """The pose as it is now."""
    return {"bones": {bone.name: (tuple(bone.location), tuple(bone.rotation_quaternion)) for bone in rig.pose.bones}}


def other_side(bone: str) -> str:
    return f"{bone[:-2]}.{'R' if bone.endswith('.L') else 'L'}" if bone.endswith((".L", ".R")) else bone


def mirrored(spec: dict) -> dict:
    """A pose that was read, for the other side. The own axes of a left and a right bone mirror each other."""
    return {"bones": {other_side(bone): ((-x, y, z), (w, a, -b, -c)) for bone, ((x, y, z), (w, a, b, c)) in spec["bones"].items()}}


BREATH = {"moves": [("Hips", (0, 0, -0.04))], "turns": [("Chest", "X", 5), ("Upper Arm.L", "Y", 4), ("Upper Arm.R", "Y", -4)]}


def idle(rig, stance=rigging.STANCE, breath=BREATH, middle=25, last=49, flame=(13, 37), sword=31, name="Idle"):
    """A clip in which the fighter waits. Without `flame` or `sword`, that part has no frames of its own."""
    new_action(rig, name)
    pose(rig, **stance)
    press_i(rig, 1)
    change(rig, **breath)
    press_i(rig, middle)
    copy_keys(rig, 1, last)
    for frame, lean in zip(flame or (), (14, -14)):
        bpy.context.scene.frame_set(frame)
        change(rig, turns=[("Flame", "Y", lean)])
        press_i(rig, frame, ["Flame"])
    if sword:
        bpy.context.scene.frame_set(sword)
        change(rig, turns=[("Hand.R", "X", 10)])
        press_i(rig, sword, ["Hand.R"])
    animating.set_range(1, last - 1)
    bpy.context.scene.frame_set(1)


def kit() -> list:
    """What a starter file needs: the body, its rig and what hangs on it. All bones are selected, because the Timeline shows the keyframes of no others, even in Object Mode."""
    select_all(bpy.data.objects["Rig"])
    return [bpy.data.objects[name] for name in ("Fighter", "Rig", "Sword", "Shield")]


def export(path, stages: dict, clips: dict, apart=None, between=None, true_to: float = 0.012):
    """The build.json of a lesson with the finished fighter."""
    handles = rigging.HANDLES
    rigging.export_rig(
        path, stages, [*rigging.PARENTS, *handles],
        loose=(rigging.HIPS, *rigging.LOOSE, *handles), props={"sword": "Sword", "shield": "Shield"}, clips=clips, apart=apart, between=between, true_to=true_to,
    )


def flipped(spec: dict) -> dict:
    """The same pose for the other side, as Paste Pose Flipped makes it."""
    return {
        "moves": [(other_side(bone), (-x, y, z)) for bone, (x, y, z) in spec["moves"]],
        "turns": [(other_side(bone), axis, angle if axis == "X" else -angle) for bone, axis, angle in spec["turns"]],
    }


# What the steps of 7-06 type. The left foot is in front, and later each pose comes flipped.
WALK = (
    ("rest", 1, ()),
    ("front_foot", 1, (("Foot IK.L", "G", "Y", -0.28), ("Foot IK.L", "R", "X", -20), ("Foot IK.L", "G", "Z", 0.02))),
    ("feet", 1, (("Foot IK.R", "G", "Y", 0.28), ("Foot IK.R", "G", "Z", 0.06), ("Foot IK.R", "R", "X", 35), ("Hips", "G", "Z", -0.07))),
    ("arms_down", 1, (("Upper Arm.L", "R", "Y", 30), ("Upper Arm.R", "R", "Y", -30))),
    ("arms", 1, (("Upper Arm.R", "R", "X", -28), ("Upper Arm.L", "R", "X", 28), ("Lower Arm.R", "R", "X", -24))),
    ("contact", 1, (("Spine", "R", "Z", 5), ("Chest", "R", "Z", 7)), "I"),
    ("passing_feet", 7, (("Foot IK.L", "Alt + G"), ("Foot IK.L", "Alt + R"), ("Foot IK.R", "Alt + G"), ("Foot IK.R", "Alt + R"), ("Foot IK.R", "G", "Z", 0.15), ("Foot IK.R", "R", "X", 20), ("Hips", "G", "Z", 0.04))),
    ("passing_arms", 7, (("Upper Arm.R", "R", "X", 30), ("Upper Arm.L", "R", "X", -30), ("Lower Arm.R", "R", "X", 12), ("Lower Arm.L", "R", "X", -12))),
    ("passing", 7, (("Spine", "R", "Z", -5), ("Chest", "R", "Z", -7)), "I"),
    ("other", 13, ("flip", 1), "I"),
    ("other_passing", 19, ("flip", 7), "I"),
    ("rough", 25, ("copy", 1)),
    ("down_front", 4, (("Hips", "G", "Z", -0.06), ("Foot IK.L", "Alt + R"))),
    ("down", 4, (("Foot IK.R", "G", "Y", 0.1), ("Foot IK.R", "R", "X", 20)), "I"),
    ("up", 10, (("Hips", "G", "Z", 0.03), ("Foot IK.R", "G", "Y", -0.06), ("Foot IK.R", "G", "Z", 0.04)), "I"),
    ("other_down", 16, ("flip", 4), "I"),
    ("other_up", 22, ("flip", 10), "I"),
)


def _swing(part: float, bend=12.0) -> list:
    """The arms and the chest in a walk: at 1 the right arm is in front, at -1 the left one."""
    return [
        ("Spine", "Z", 5 * part), ("Chest", "Z", 7 * part), ("Upper Arm.L", "Y", 30), ("Upper Arm.R", "Y", -30),
        ("Upper Arm.R", "X", -28 * part), ("Upper Arm.L", "X", 28 * part), ("Lower Arm.R", "X", -bend - 12 * part), ("Lower Arm.L", "X", -bend + 12 * part),
    ]  # fmt: skip


# One step of another walk, for the exercise: the left foot is in front, and the other step is each pose flipped.
CONTACT = {"moves": [("Hips", (0, 0, -0.07)), ("Foot IK.L", (0, -0.28, 0.02)), ("Foot IK.R", (0, 0.28, 0.06))], "turns": [("Foot IK.L", "X", -20), ("Foot IK.R", "X", 35), *_swing(1)]}
DOWN = {"moves": [("Hips", (0, 0, -0.11)), ("Foot IK.L", (0, -0.14, 0)), ("Foot IK.R", (0, 0.27, 0.12))], "turns": [("Foot IK.R", "X", 50), *_swing(0.7)]}
PASSING = {"moves": [("Hips", (0, 0, -0.03)), ("Foot IK.R", (0, 0.04, 0.15))], "turns": [("Foot IK.R", "X", 20), *_swing(0)]}
UP = {"moves": [("Hips", (0, 0, -0.02)), ("Foot IK.L", (0, 0.14, 0.01)), ("Foot IK.R", (0, -0.2, 0.12))], "turns": [("Foot IK.L", "X", 6), ("Foot IK.R", "X", -8), *_swing(-0.7)]}
STEP = ((1, CONTACT), (4, DOWN), (7, PASSING), (10, UP))


def walk(rig, step=None, name="Walk", half=12, both=True, close=True, until=None):
    """A walk in place: the one of lesson 7-06, all of it or `until` a step, or one from other poses. Without `both`, only the first step has keyframes."""
    if step is None:
        pose(rig)
        make(rig, name, WALK, until)
    else:
        new_action(rig, name)
        poses = [*step, *([(frame + half, flipped(spec)) for frame, spec in step] if both else [])]
        for frame, spec in poses:
            pose(rig, **spec)
            press_i(rig, frame)
        if close:
            copy_keys(rig, 1, 1 + 2 * half)
    animating.set_range(1, 2 * half)
    bpy.context.scene.frame_set(1)


GUARD = rigging.STANCE
# What the steps of 7-07 type, from the guard on. The body goes back with the sword, the left foot steps to the front as
# the sword cuts through the enemy, and then the sword can't stop at once.
ATTACK = (
    ("guard", 1, (), "I"),
    ("both_ends", 33, ("copy", 1)),
    ("wind_body", 9, (("Hips", "G", "Y", 0.06), ("Spine", "R", "Z", -10), ("Chest", "R", "Z", -15), ("Chest", "R", "X", -10))),
    ("wind", 9, (("Upper Arm.R", "R", "X", -15), ("Upper Arm.R", "R", "Y", 15), ("Lower Arm.R", "R", "Z", 30), ("Lower Arm.R", "R", "Y", 15), ("Hand.R", "R", "Y", -40), ("Hand.R", "R", "X", -40)), "I"),
    ("strike_legs", 12, (("Foot IK.L", "G", "Y", -0.2), ("Hips", "G", "Y", -0.28), ("Foot IK.R", "R", "X", 20), ("Knee Pole.L", "G", "Y", -0.15), ("Look", "G", "Y", -0.2))),
    ("strike_body", 12, (("Spine", "R", "Z", 35), ("Chest", "R", "Z", 35), ("Chest", "R", "X", 15))),
    ("strike_arm", 12, (("Upper Arm.R", "R", "Z", 60), ("Upper Arm.R", "R", "Y", 55), ("Lower Arm.R", "R", "Y", 45), ("Lower Arm.R", "R", "Z", -45), ("Hand.R", "R", "X", 45), ("Hand.R", "R", "Z", 45))),
    ("strike", 12, (("Upper Arm.L", "R", "Z", 50), ("Upper Arm.L", "R", "Y", 15), ("Lower Arm.L", "R", "Y", -20)), "I"),
    ("follow_body", 15, (("Hips", "G", "Z", -0.03), ("Spine", "R", "Z", 10), ("Chest", "R", "Z", 10))),
    ("follow", 15, (("Upper Arm.R", "R", "X", 30), ("Upper Arm.R", "R", "Z", 20), ("Lower Arm.R", "R", "Z", 20), ("Hand.R", "R", "X", 45), ("Hand.R", "R", "Z", -55)), "I"),
    ("held", 21, ("copy", 15)),
)
# What the steps of 7-08 type: the chest flies back, and the head comes after it.
HIT = (
    ("guard", 1, (), "I"),
    ("both_ends", 16, ("copy", 1)),
    ("hit_body", 4, (("Hips", "G", "Y", 0.14), ("Spine", "R", "X", -12), ("Chest", "R", "X", -20), ("Chest", "R", "Z", -10), ("Flame", "R", "X", -45))),
    ("hit_arm", 4, (("Upper Arm.R", "R", "Y", -15), ("Lower Arm.R", "R", "Z", 30), ("Lower Arm.R", "R", "Y", -25), ("Hand.R", "R", "X", 35), ("Hand.R", "R", "Z", -30))),
    ("hit", 4, (("Lower Arm.L", "R", "Y", 25), ("Lower Arm.L", "R", "X", 35)), "I"),
)


def attack(rig, blow=None, name="Attack"):
    """One blow with the sword. It is no loop: it begins and ends in the guard."""
    new_action(rig, name)
    blow = blow or BLOW
    for frame, spec in blow:
        pose(rig, **spec)
        press_i(rig, frame)
    animating.set_range(1, blow[-1][0])
    bpy.context.scene.frame_set(1)


# A blow from above, for the broad fighter in its own stance.
RAISED = {
    "moves": [("Hips", (0, 0.06, -0.06)), *rigging.LUNGE["moves"][1:]],
    "turns": [
        ("Spine", "X", -8), ("Chest", "X", -14), ("Flame", "X", -10),
        ("Upper Arm.R", "Y", 105), ("Upper Arm.R", "X", -15), ("Hand.R", "Y", -105), ("Lower Arm.R", "X", -45), ("Hand.R", "X", -45),
        ("Upper Arm.L", "Z", -45), ("Lower Arm.L", "Z", -45),
    ],
}
CHOP = {
    "moves": [("Hips", (0, -0.16, -0.2)), ("Foot IK.L", (0.08, -0.42, 0)), *rigging.LUNGE["moves"][2:]],
    "turns": [
        ("Spine", "X", 11), ("Chest", "X", 12), ("Flame", "X", 30),
        ("Upper Arm.R", "Z", 78), ("Upper Arm.R", "X", -14), ("Lower Arm.R", "Z", 12), ("Hand.R", "X", 68),
        ("Upper Arm.L", "Z", 5), ("Lower Arm.L", "Z", -40),
    ],
}
LANDED = {
    "moves": [("Hips", (0, -0.17, -0.24)), *CHOP["moves"][1:]],
    "turns": [
        ("Spine", "X", 16), ("Chest", "X", 18), ("Flame", "X", 5),
        ("Upper Arm.R", "Z", 82), ("Upper Arm.R", "X", 12), ("Lower Arm.R", "Z", 12), ("Hand.R", "X", 95),
        ("Upper Arm.L", "Z", 10), ("Lower Arm.L", "Z", -35),
    ],
}
HEAVY_BLOW = ((1, rigging.LUNGE), (13, RAISED), (16, CHOP), (19, LANDED), (27, LANDED), (41, rigging.LUNGE))


# The same for the broad fighter of the exercise, in its own stance.
THROWN = {
    "moves": [("Hips", (0.02, 0.17, -0.16)), ("Look", (0.15, 0, 0.2))],
    "turns": [
        ("Spine", "X", -12), ("Chest", "X", -16), ("Spine", "Z", -14), ("Chest", "Z", -16), ("Flame", "X", -30),
        ("Upper Arm.R", "Y", 25), ("Upper Arm.R", "Z", 5), ("Lower Arm.R", "Y", 25), ("Hand.R", "Z", 40), ("Hand.R", "X", 20),
        ("Upper Arm.L", "Y", -15), ("Upper Arm.L", "Z", -35), ("Lower Arm.L", "Z", -45),
    ],
}


def stagger(stance=GUARD) -> tuple:
    """The hit begins and ends in the stance of the fighter. For the guard it is the one of lesson 7-08."""
    if stance is GUARD:
        return THE_HIT
    look = [part for part in stance["moves"][1:] if part[0] != "Look"]
    return (1, stance), (4, {"moves": [THROWN["moves"][0], *look, THROWN["moves"][-1]], "turns": THROWN["turns"]}), (16, stance)


def after(first, second) -> tuple:
    """Two clips in one, as a game plays them one after the other. They meet in the same pose."""
    end = first[-1][0]
    return (*first, *((frame + end - 1, spec) for frame, spec in second[1:]))


def _played(clip: tuple) -> tuple:
    """The poses that a clip from the guard has at its keyframes."""
    rig = bpy.data.objects["Rig"]
    pose(rig, **GUARD)
    make(rig, "Read", clip)
    poses = []
    for frame in animating.key_frames(rig):
        bpy.context.scene.frame_set(frame)
        poses.append((frame, read_pose(rig)))
    return tuple(poses)


common.reset_scene()
rigging.complete()
BLOW, THE_HIT = _played(ATTACK), _played(HIT)
common.reset_scene()
