"""Gives the fighter of lesson 8-03 a hit point, proves the checks on real exports and writes the shapes of lesson 10-07.

It also plays the blow as FighterHit.cs does, with the places that stand in the exported file: at each number of pictures
in a second, the enemy of the steps must be hit once, and only from the hit frame on.

Run it with `node scripts/run-blender.mjs solutions/10-07-the-hit.py`, then `npm run sync`.
"""

import importlib.util
import json
import math
import re
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import acting  # noqa: E402
import animating  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import fighter  # noqa: E402
import panels  # noqa: E402
import rigging  # noqa: E402
import shipping  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "10-07-the-hit"
FILE = "fighter.fbx"
POINT = "Hit Point"
SCRIPT = Path(__file__).resolve().parents[1] / "lessons/assets" / LESSON_ID / "FighterHit.cs"
MOVE = SCRIPT.parents[1] / "8-04-fighter-in-unity/FighterMove.cs"
# The settings of lesson 8-03, and Empty with them.
SHIPPED = {**shipping.RIGGED, "object_types": {"ARMATURE", "MESH", "EMPTY"}}
SIZE, UP_THE_BLADE = 0.3, 0.5
HIT_FRAME, HEAVY_FRAME = 12, 16
# Where the steps put the enemy, in meters in front of the fighter, and the size of its Capsule Collider.
AWAY, RADIUS, HEIGHT = 1.5, 0.3, 1.8

_spec = importlib.util.spec_from_file_location("clips_lesson", Path(__file__).with_name("8-03-animation-clips.py"))
clips_lesson = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(clips_lesson)
from blearn import hit_rules  # noqa: E402

GUARD, LUNGE = rigging.STANCE, rigging.LUNGE
# Building a body empties the scene, and only the first time. So it happens here, and not after the enemy is made.
rigging.add_body(fighter.BRUTE)
common.reset_scene()
# The attack of the lessons for the broad fighter: the same blow, from its own stance.
OWN_BLOW = ((1, LUNGE), *acting.BLOW[1:-1], (33, LUNGE))


# What the learner makes.


def add_point(weapon="Sword", up=UP_THE_BLADE, size=SIZE, name=POINT):
    """An empty on the blade: added with Shift + A, hung on the weapon with Object (Without Inverse) and moved along its own Z."""
    bpy.ops.object.select_all(action="DESELECT") if bpy.context.mode == "OBJECT" else None
    bpy.ops.object.empty_add(type="SPHERE", radius=1)
    ball = bpy.context.object
    ball.name, ball.empty_display_size = name, size
    if weapon:
        blade = bpy.data.objects[weapon]
        blade.select_set(True)
        bpy.context.view_layer.objects.active = blade
        bpy.ops.object.parent_no_inverse_set()
        facts.click(ball)
        bpy.ops.transform.translate(value=(0, 0, up), orient_type="LOCAL")
    return ball


def add_marker(name: str, frame: int):
    return bpy.context.scene.timeline_markers.new(name, frame=frame)


def ready(heavy=acting.HEAVY_BLOW, blow=OWN_BLOW, marks=((("Attack", HIT_FRAME), ("Heavy", HEAVY_FRAME)))):
    """The answer to the exercise: the broad fighter with two attacks, two markers and a hit point."""
    common.reset_scene()
    rig = clips_lesson.clips(rigging.complete(plan=fighter.BRUTE), LUNGE, blow, clips_lesson.OWN_HIT)
    idle = rig.animation_data.action
    if heavy:
        acting.attack(rig, heavy, name="Heavy")
    rig.animation_data.action = idle
    animating.set_range(1, 48)
    for name, frame in marks:
        add_marker(name, frame)
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    return rig


# The shapes for the site. The viewer draws no empties, so the ball is three thin rings here.


def add_ball(size: float, at=None):
    """The rings of the empty on the page. Without `at` they hang on the sword as the empty does, up the blade by `size[1]`."""
    bm = bmesh.new()
    for axis in ("X", "Y", "Z"):
        turn = Matrix.Rotation(math.radians(90), 3, axis) if axis != "Z" else Matrix.Identity(3)
        loops = []
        for number in range(14):
            angle = math.tau * number / 14
            out = Vector((math.cos(angle), math.sin(angle), 0))
            loops.append([bm.verts.new(turn @ (out * (1 + 0.014 * math.cos(side)) + Vector((0, 0, 0.014 * math.sin(side))))) for side in (0, math.tau / 3, 2 * math.tau / 3)])
        for one, other in zip(loops, [*loops[1:], loops[0]]):
            for side in range(3):
                bm.faces.new((one[side], other[side], other[(side + 1) % 3], one[(side + 1) % 3]))
    ball = animating.made("Ball", bm, {"color": "#F0A030"})
    ball.scale = [max(size, 1e-6)] * 3
    if at is not None:
        ball.location = at
    return ball


def on_blade(ball, up: float):
    ball.parent = bpy.data.objects["Sword"]
    ball.location = (0, 0, up)


def add_enemy():
    """A second fighter in one gray, with its weapons in the same mesh, so that the page draws it as one thing. It has fewer points, to keep the file small."""
    rig = rigging.complete()
    body = bpy.data.objects["Fighter"]
    for name, bone in (("Sword", "Hand.R"), ("Shield", "Lower Arm.L")):
        thing = bpy.data.objects[name]
        there = thing.matrix_world.copy()
        thing.parent = None
        thing.matrix_world = there
        thing.vertex_groups.new(name=bone).add(range(len(thing.data.vertices)), 1, "REPLACE")
        facts.click(thing)
        body.select_set(True)
        bpy.context.view_layer.objects.active = body
        bpy.ops.object.join()
    body.data.materials.clear()
    # Their names must be free for the fighter that comes next.
    for material in [material for material in bpy.data.materials if not material.users]:
        bpy.data.materials.remove(material)
    gray = bpy.data.materials.new("Enemy")
    gray.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = common.linear_of("#6A6F7A")
    body.data.materials.append(gray)
    for face in body.data.polygons:
        face.material_index = 0
    body.name, rig.name = "Enemy", "Enemy Rig"
    facts.click(body)
    fewer = body.modifiers.new("Fewer", "DECIMATE")
    fewer.ratio = 0.3
    bpy.ops.object.modifier_move_to_index(modifier="Fewer", index=0)
    bpy.ops.object.modifier_apply(modifier="Fewer")
    return rig


def scene(plan=fighter.FIGHTER, size=0.0, up=0.0, at=None, enemy=None):
    """The fighter in its rest pose, the ball, and an enemy that is folded to a point as long as no step has one."""
    foe = add_enemy()
    foe.location = (0, -AWAY, 0)
    foe.rotation_euler.z = math.pi
    if not enemy:
        foe.location, foe.scale = (0, 0, 0.9), [1e-4] * 3
    rig = rigging.complete(plan=plan)
    ball = add_ball(size, at)
    if at is None:
        on_blade(ball, up)
    if enemy == "guard":
        acting.pose(foe, **GUARD)
    return rig, foe


def still(spec, plan=fighter.FIGHTER, **more):
    def make():
        rig, _foe = scene(plan, **more)
        acting.pose(rig, **spec)

    return make


def swing(plan=fighter.FIGHTER, blow=acting.BLOW, **more):
    def make():
        rig, _foe = scene(plan, **more)
        acting.attack(rig, blow)

    return make


def fight():
    """The last blow of a fight. The enemy flies back in the hit frame, and falls as the script lets it fall."""
    rig, foe = scene(size=SIZE, up=UP_THE_BLADE, enemy="guard")
    acting.attack(rig, acting.BLOW)
    end = acting.BLOW[-1][0]
    acting.attack(foe, [(1, GUARD), *((HIT_FRAME + frame - 1, spec) for frame, spec in acting.THE_HIT), (end, GUARD)])
    fall = numbers()
    for frame in range(HIT_FRAME, end + 1):
        fallen = math.radians(min(90, (frame - HIT_FRAME) / 24 * fall["FallSpeed"]))
        foe.rotation_euler = (-fallen, 0, math.pi)
        foe.location.z = fall["LiesAt"] * math.sin(fallen)
        for channel in ("rotation_euler", "location"):
            foe.keyframe_insert(channel, frame=frame)
    for curve in animating.curves_of(foe):
        if "pose" not in curve.data_path:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"
    bpy.context.scene.frame_set(1)


STRIKE = acting.BLOW[2][1]
FEET = (0, 0, 0)
STAGES = {
    "guard": still(GUARD),
    "wind": still(acting.BLOW[1][1]),
    "strike": still(STRIKE),
    "ball": still(STRIKE, size=1, at=FEET),
    "small": still(STRIKE, size=SIZE, at=FEET),
    "grip": still(STRIKE, size=SIZE),
    "blade": still(STRIKE, size=SIZE, up=UP_THE_BLADE),
    "ready": still(GUARD, size=SIZE, up=UP_THE_BLADE),
    "facing": still(GUARD, size=SIZE, up=UP_THE_BLADE, enemy="guard"),
    "own": still(LUNGE, fighter.BRUTE, size=SIZE, up=UP_THE_BLADE),
}
CLIPS = {
    "swing": ("ready", swing(size=SIZE, up=UP_THE_BLADE), 1, 33, None),
    "fight": ("facing", fight, 1, 33, None),
    "answer": ("own", swing(fighter.BRUTE, acting.HEAVY_BLOW, size=SIZE, up=UP_THE_BLADE), 1, 41, None),
}


def export(path):
    handles = rigging.HANDLES
    rigging.export_rig(
        path, STAGES, [*rigging.PARENTS, *handles], loose=(rigging.HIPS, *rigging.LOOSE, *handles),
        props={"sword": "Sword", "shield": "Shield", "ball": "Ball", "enemy": "Enemy"}, clips=CLIPS, apart=["facing", "own"], true_to=0.1,
    )


def numbers() -> dict:
    """The numbers of the script, by name."""
    return {name: float(value) for name, value in re.findall(r"(?:float|int) (\w+) = ([\d.]+)f?;", SCRIPT.read_text())}


starter = clips_lesson.starter


# What is proved.


def slowed(blow, by: float):
    """The same poses at other frames, as with S over the Timeline."""
    return tuple((round(1 + (frame - 1) * by), spec) for frame, spec in blow)


def bone_point(rig):
    """A bone in the blade in place of the empty. Deform is on for a new bone, so the export of lesson 8-03 takes it."""
    playing = rig.animation_data.action
    rig.animation_data.action = None
    acting.pose(rig)
    blade = bpy.data.objects["Sword"]
    bpy.context.view_layer.update()
    here = rig.matrix_world.inverted() @ blade.matrix_world @ Vector((0, 0, UP_THE_BLADE))
    with rigging.editing(rig) as bones:
        made = bones.new(POINT)
        made.head, made.tail = here, here + Vector((0, 0, 0.1))
        made.parent = bones["Hand.R"]
    rig.animation_data.action = playing
    bpy.context.scene.frame_set(1)


def rehang(bone=None):
    """The empty on a bone, or on the whole rig, where it is now."""
    ball, rig = bpy.data.objects[POINT], bpy.data.objects["Rig"]
    bpy.context.view_layer.update()
    here = ball.matrix_world.copy()
    ball.parent, ball.parent_type = rig, "BONE" if bone else "OBJECT"
    ball.parent_bone = bone or ""
    bpy.context.view_layer.update()
    ball.matrix_world = here


def shove(by, name=POINT):
    ball = bpy.data.objects[name]
    ball.location = ball.location + Vector(by)


def mark(name: str, frame: int):
    bpy.context.scene.timeline_markers[name].frame = frame


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    with shipping.folder() as ship:

        def answer(change=None, point=True, settings=SHIPPED, **options):
            rig = ready(**options)
            if point:
                add_point()
            if change:
                change()
            ship(FILE, **settings)
            return rig

        lands = ("Attack hits", "Heavy hits in the frame")
        answer()
        good("the fighter of the picture")
        bpy.context.scene.frame_set(14)
        good("at another frame")
        bpy.data.objects["Rig"].animation_data.action = bpy.data.actions["Heavy"]
        bpy.context.scene.frame_set(17)
        good("while Heavy plays")
        rigging.on_bone(bpy.data.objects["Rig"], "Hand.R")
        good("in Pose Mode")
        bpy.ops.object.mode_set(mode="OBJECT")
        facts.click(bpy.data.objects["Sword"])
        bpy.ops.object.mode_set(mode="EDIT")
        good("in Edit Mode of the sword")
        bpy.ops.object.mode_set(mode="OBJECT")
        rig = ready()
        bone_point(rig)
        ship(FILE, **shipping.RIGGED)
        good("a bone in the blade, and the export of lesson 8-03")
        answer(lambda: rehang("Hand.R"))
        good("the empty hangs on the bone of the hand")
        answer(lambda: setattr(bpy.data.objects["Sword"], "name", "Axe"))
        good("a weapon with another name")
        answer(lambda: [shove((0, 0, -0.12)), setattr(bpy.data.objects[POINT], "empty_display_type", "PLAIN_AXES")])
        good("a point in the middle of the blade, drawn as axes")
        answer(lambda: setattr(bpy.data.objects[POINT], "scale", (0.3, 0.3, 0.3)))
        good("a point that was made small with S")
        answer(lambda: shove((0, 0, 0.28)))
        good("a point at the tip")
        answer(lambda: setattr(bpy.context.scene.timeline_markers["Heavy"], "name", "heavy"))
        good("a marker in small letters")
        answer(heavy=slowed(acting.HEAVY_BLOW, 1.5), marks=(("Attack", 12), ("Heavy", 24)))
        good("a slower Heavy, with its hit at 24")
        answer(heavy=slowed(OWN_BLOW, 1.8), blow=acting.HEAVY_BLOW, marks=(("Attack", 16), ("Heavy", 21)))
        good("the two attacks the other way around")
        answer(lambda: setattr(bpy.context.scene.render, "fps", 30))
        good("30 frames in a second")
        answer(marks=(("Attack", 13), ("Heavy", 17)))
        good("both markers one frame later")

        starter()
        ship(FILE, **shipping.RIGGED)
        bad("the starter file", "There is a clip", "Heavy begins", "Heavy ends", "Hit Point hangs", "Hit Point is in the front", "Each attack", "The file holds", "Hit Point is in the file", *lands, silent=("There is no action", "No armature"))
        answer(heavy=None, marks=(("Attack", HIT_FRAME),))
        bad("the model of the steps", "There is a clip", "Heavy begins", "Heavy ends", "Each attack", "The file holds", "Heavy hits in the frame")
        answer(point=False)
        bad("no empty", "Hit Point hangs", "Hit Point is in the front", "Hit Point is in the file", *lands)
        answer(lambda: setattr(bpy.data.objects[POINT], "name", "Empty"))
        bad("the empty has no name", "Hit Point hangs", "Hit Point is in the front", "Hit Point is in the file", *lands)
        answer(settings=shipping.RIGGED)
        bad("Empty is off in the export", "Hit Point is in the file", *lands)
        answer(lambda: shove((0, 0, -UP_THE_BLADE)))
        bad("the empty is still at the grip", "Hit Point is in the front")
        answer(lambda: shove((0.2, 0, 0)))
        bad("the empty is beside the blade", "Hit Point is in the front")
        answer(lambda: rehang())
        bad("the empty hangs on the rig and on no bone", "Hit Point hangs", "Hit Point is in the front", "Hit Point is in the file", *lands)
        answer(lambda: rehang("Chest"))
        bad("the empty hangs on the chest", "Hit Point hangs", "Hit Point is in the front", "Hit Point is in the file")

        def loose():
            bpy.context.view_layer.update()
            ball = bpy.data.objects[POINT]
            here = ball.matrix_world.copy()
            ball.parent = None
            ball.matrix_world = here

        answer(loose)
        bad("the empty hangs on nothing", "Hit Point hangs", "Hit Point is in the front", "Hit Point is in the file", *lands)
        answer(marks=(("Attack", HIT_FRAME),))
        bad("no marker for Heavy", "Each attack", "Heavy hits in the frame")
        answer(marks=(("Attack", HIT_FRAME), ("F_16", HEAVY_FRAME)))
        bad("the marker has the name that Blender gives it", "Each attack", "Heavy hits in the frame")
        answer(lambda: mark("Heavy", 13))
        bad("the marker of Heavy is at the wind-up", "Each attack", "Heavy hits in the frame")
        answer(lambda: mark("Heavy", 24))
        bad("the marker of Heavy is where the body holds", "Heavy hits in the frame")
        answer(lambda: mark("Attack", 9))
        bad("the marker of Attack is at the wind-up", "Attack hits")
        answer(lambda: mark("Attack", 11))
        good("the marker of Attack is one frame early, and the sword is in front already")
        answer(lambda: mark("Heavy", 60))
        bad("the marker of Heavy is behind the end of the clip", "Each attack", "Heavy hits in the frame")
        answer(heavy=slowed(OWN_BLOW, 1.5), marks=(("Attack", 12), ("Heavy", 17)))
        bad("Heavy is Attack, only slower", "Heavy hits in the frame")
        answer()
        shove((0, 0, 0.1))
        bad("the empty was moved after the export", "Hit Point is in the file")
        ready(heavy=None)
        add_point()
        ship(FILE, **SHIPPED)
        rig = bpy.data.objects["Rig"]
        acting.attack(rig, acting.HEAVY_BLOW, name="Heavy")
        bad("Heavy was made after the export", "The file holds", "Heavy hits in the frame")
        ship(None)
        bad("no export", "fighter.fbx is", "In the file", "Only the bones", "The file holds", "Hit Point is in the file", *lands, silent="No file")
    return proofs


def prove_steps(lesson) -> list:
    """Does the steps in Blender, and compares the Timeline, the fighter, the ball and the panels with the page."""
    step = animating.Following(lesson, meshes=("Fighter", "Sword", "Shield"))
    said = {name: one["text"] for name, one in step.steps.items()}
    now, scene_now = bpy.context.scene, []
    rig = bpy.data.objects["Rig"]
    build = json.loads((common.repo_root() / "lessons/assets" / LESSON_ID / "build.json").read_text())

    def seen(name, *parts):
        studio.said(said[name], *parts)
        bpy.context.view_layer.update()
        if "timeline" in step.steps[name]:
            step.at(name)
        chosen = sorted("rig" if obj.type == "ARMATURE" else "ball" if obj.type == "EMPTY" else obj.name.lower() for obj in bpy.context.selected_objects)
        facts.expect(f"what is selected in {name}", chosen, sorted(step.steps[name]["select"]))
        if POINT in bpy.data.objects and "clip" not in step.steps[name]:
            points = build["shapes"][step.steps[name]["model"]]
            own = sorted({vertex for face in build["groups"]["ball"] for vertex in build["faces"][face]})
            places = [Vector(points[3 * vertex : 3 * vertex + 3]) for vertex in own]
            middle = sum(places, Vector()) / len(places)
            ball = bpy.data.objects[POINT]
            facts.expect(f"the ball of {name} is where the empty is", (middle - ball.matrix_world.translation).length < 0.003, True)
            facts.expect(f"the size of the ball of {name}", abs(max((place - middle).length for place in places) / ball.empty_display_size - 1) < 0.03, True)
        scene_now.append(name)

    facts.click(rig)
    acting.select_all(rig)
    seen("s1")
    rig.animation_data.action = bpy.data.actions["Attack"]
    now.frame_end = 33
    seen("s2", "choose Attack", "set End to 33")
    panels.assert_panel(step.steps["s2"], "s2")
    now.frame_set(9)
    for _press in range(3):
        bpy.ops.screen.frame_offset(delta=1)
    seen("s3", "Go to frame 9", "Right Arrow three times", "At frame 12")
    facts.expect("the frame of the marker", now.frame_current, HIT_FRAME)
    with animating.over_timeline():
        bpy.ops.marker.add()
        bpy.ops.marker.rename(name="Attack")
    seen("s4", "Marker > Add Marker", "Marker > Rename Marker, type Attack")
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.object.empty_add(type="SPHERE")
    ball = bpy.context.object
    seen("s5", "Empty > Sphere")
    ball.name, ball.empty_display_size = POINT, SIZE
    seen("s6", f"type {POINT} and", f"set Size to {SIZE}")
    panels.assert_panel(step.steps["s6"], "s6")
    sword = bpy.data.objects["Sword"]
    sword.select_set(True)
    bpy.context.view_layer.objects.active = sword
    bpy.ops.object.parent_no_inverse_set()
    seen("s7", "hold Shift and click the blade".replace("hold", "Hold"), "Object (Without Inverse)")
    facts.click(ball)
    bpy.ops.transform.translate(value=(0, 0, UP_THE_BLADE), orient_type="LOCAL")
    seen("s8", "Press G, then Z two times, type 0.5")
    now.frame_set(1)
    seen("s9")
    facts.expect("the marker and the hit frame in the script", (now.timeline_markers["Attack"].frame, numbers()["hitFrame"]), (HIT_FRAME, HIT_FRAME))
    panels.assert_panel(step.steps["s10"], "s10", shipping.RIGGED)
    panels.assert_panel(step.steps["s11"], "s11", SHIPPED)
    studio.said(said["s10"], "Apply Scalings to FBX All", "Only Deform Bones on", "Add Leaf Bones off")
    return [step.done(), f"the ball stands where the empty is in {', '.join(scene_now)}"]


def prove_unity(lesson) -> list:
    """The numbers of the Inspector, and the blow of the steps played as the script plays it."""
    text, fall = SCRIPT.read_text(), numbers()
    for step in lesson["steps"]:
        rows = step.get("panel", {}).get("rows", []) if step["mode"] == "unity" else []
        for row in rows:
            if row.get("point") and "header" not in row:
                value = ", ".join(row["xyz"]) if "xyz" in row else row["number"]
                if not re.search(rf"{row['label']}\b[^.]*? (?:is|to) (?:\d+ and [^.]*? to )?{re.escape(value)}\b", step["text"]):
                    common.fail(f"{step['id']}: the text does not say {row['label']} {value}")
        script = {row["label"]: float(row["number"]) for row in rows if "Hit Frame" in row.get("label", "") or row.get("label") in ("Reach", "Health")}
        if script:
            facts.expect(f"the script in the Inspector of {step['id']}", script, {"Hit Frame": fall["hitFrame"], "Heavy Hit Frame": fall["heavyHitFrame"], "Reach": fall["reach"], "Health": fall["health"]})
    facts.expect("the size of the ball and the reach", fall["reach"], SIZE)
    places = next(step for step in lesson["steps"] if step["id"] == "s17")["panel"]["rows"]
    body = {row["label"]: row for row in next(step for step in lesson["steps"] if step["id"] == "s18")["panel"]["rows"] if "label" in row}
    facts.expect("where the enemy stands", places[1]["xyz"], ["0", "0", f"{AWAY:g}"])
    facts.expect("its collider", (body["Center"]["xyz"], body["Radius"]["number"], body["Height"]["number"]), (["0", f"{HEIGHT / 2:g}", "0"], f"{RADIUS:g}", f"{HEIGHT:g}"))
    lines = []
    for name, make, blows in (
        ("the fighter of the steps", starter, (("Attack", fall["hitFrame"]),)),
        ("the fighter of the exercise", ready, (("Attack", fall["hitFrame"]), ("Heavy", fall["heavyHitFrame"]))),
    ):
        with shipping.folder() as ship:
            make()
            add_point()
            ship(FILE, **SHIPPED)
            moves = hit_rules._Moves(str(Path(bpy.data.filepath).parent / FILE))
            for clip, frame in blows:
                last = bpy.data.actions[clip].frame_range[1]
                found = {rate: _strikes(moves, clip, frame, last, rate, fall) for rate in (20, 30, 60, 144)}
                early = [at for at in found.values() if at is None or not frame <= at < frame + 1.3]
                if early:
                    common.fail(f"{clip} of {name} finds the enemy at {found}, and its hit frame is {frame}")
                lines.append(f"{clip} of {name} finds the enemy {AWAY} m away at frame " + ", ".join(f"{at:.1f} with {rate} pictures in a second" for rate, at in found.items()))
                if name.endswith("steps"):
                    late = _strikes(moves, clip, 24, last, 60, fall)
                    facts.expect("with Hit Frame 24 the enemy flies back later", late is not None and late >= 24, True)
                    lines.append(facts.expect("an enemy 3 m away is not hit", _strikes(moves, clip, frame, last, 60, fall, 3), None))
                    print_path(moves, clip, last)
    common.reset_scene()
    fight()
    lows = []
    # The point of its sword goes into the ground, because its hand is behind its head. The body must not.
    armed = bpy.data.objects["Enemy"].vertex_groups["Hand.R"].index
    for frame in range(HIT_FRAME, 34):
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()
        foe = bpy.data.objects["Enemy"].evaluated_get(bpy.context.evaluated_depsgraph_get())
        lows.append(min((foe.matrix_world @ vert.co).z for vert in foe.data.vertices if all(group.group != armed for group in vert.groups)))
    if min(lows) < -0.03 or not -0.01 < lows[-1] < 0.03:
        common.fail(f"the beaten enemy sinks into the floor or stays in the air: {[round(low, 3) for low in lows]}")
    lines.append(f"the lowest point of the enemy while it falls is at {min(lows) * 100:.1f} cm, and at {lows[-1] * 100:.1f} cm when it lies")
    if "GetComponent<FighterMove>" not in text or not MOVE.exists():
        common.fail("the script must work together with FighterMove.cs of lesson 8-04")
    return lines


def _strikes(moves, clip, start, last, rate, fall, away=AWAY) -> float | None:
    """The first frame in which the ball touches the capsule of the enemy, seen `rate` times in a second."""
    number, curves = moves.find(POINT), moves.clip("Rig", clip)
    for picture in range(int((last - 1) / 24 * rate) + 1):
        # The first picture comes at any moment of the first frame. A little late is the worst case.
        second = (picture + 0.99) / rate
        frame = 1 + second * 24
        if not start <= frame <= start + fall["CutsFor"]:
            continue
        x, y, z = moves.place(number, curves, second)
        up = min(max(z, RADIUS), HEIGHT - RADIUS)
        if (Vector((x, y, z)) - Vector((0, -away, up))).length <= fall["reach"] + RADIUS:
            return frame
    return None


def print_path(moves, clip, last):
    """With --path FILE, where Hit Point is in each frame, in the axes of Unity. FighterHitTest.cs reads it."""
    if "--path" in sys.argv:
        number, curves = moves.find(POINT), moves.clip("Rig", clip)
        places = [moves.place(number, curves, frame / 24) for frame in range(int(last))]
        Path(sys.argv[sys.argv.index("--path") + 1]).write_text("\n".join(f"{-x:.4f} {z:.4f} {-y:.4f}" for x, y, z in places))


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_steps(lesson), *prove_unity(lesson)], {}, limits=(1_500_000, 0), near=0.02)
