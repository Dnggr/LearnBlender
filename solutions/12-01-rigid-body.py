"""Knocks down the wall of lesson 12-01 as the steps do, proves the checks and exports the shapes and the clips.

Run it with `node scripts/run-blender.mjs solutions/12-01-rigid-body.py`, then `npm run sync`.
Blender's own rigid bodies move everything here, and they give the same result in the window.
"""

import sys
import tempfile
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import animating  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import knocking  # noqa: E402
import panels  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "12-01-rigid-body"
STONES = 14
STONE_NAMES = ["Stone", *(f"Stone.{number:03}" for number in range(1, STONES))]
PARTS = {"floor": "Floor", "ramp": "Ramp", **{f"stone_{number + 1}": name for number, name in enumerate(STONE_NAMES)}, "ball": "Ball"}
CRATES = {f"crate_{number + 1}": "Crate" + (f".{number:03}" if number else "") for number in range(8)}
SUNK, FALL_END, SHOT_END, POP_END, TOWER_END = 0.1, 16, 12, 22, 100
TRUE_TO, ROUGH = 0.06, 0.12


def scene(passive=("Floor", "Ramp"), ramp="MESH", ball="SPHERE", mass=10.0, low=0.0, end=knocking.END):
    """The wall with its bodies, as it is after some of the steps.

    It comes from the starter file: the order of the objects in the scene decides how the stones land.
    """
    facts.load_starter({"id": LESSON_ID, "starter": "starter.blend"})
    things = [bpy.data.objects[name] for name in PARTS.values()]
    knocking.add_bodies(things)
    objects = bpy.data.objects
    for name in passive:
        objects[name].rigid_body.type = "PASSIVE"
    objects["Ramp"].rigid_body.collision_shape = ramp
    objects["Ball"].rigid_body.collision_shape = ball
    objects["Ball"].rigid_body.mass = mass
    objects[STONE_NAMES[-1]].location.z -= low
    bpy.context.scene.frame_end = end
    return things


def baked():
    things = scene()
    knocking.bake(things, knocking.END)
    return things


def sunk():
    knocking.starter()
    bpy.data.objects[STONE_NAMES[-1]].location.z -= SUNK


def fallen():
    baked()
    bpy.context.scene.frame_set(knocking.END)


def export(path):
    colors = {**{part: knocking.COLORS["stone"] for part in PARTS}, **{part: knocking.COLORS["crate"] for part in CRATES}}
    colors |= {part: knocking.COLORS[part] for part in ("floor", "ramp", "ball")}
    common.reset_scene()
    for number, stone in enumerate(knocking.wall()):
        colors[f"stone_{number + 1}"] = knocking.COLORS["dark" if stone.data.materials[0].diffuse_color[:] and number % 3 == 1 else "stone"]
    show = animating.Show({**PARTS, **CRATES}, colors)
    show.shape("rest", knocking.starter)
    show.shape("sunk", sunk)
    show.shape("fallen", fallen)
    show.clip("breaks", "rest", scene, 1, knocking.END, true_to=TRUE_TO)
    show.clip("breaks_keys", "rest", baked, 1, knocking.END, obj="Ball", true_to=TRUE_TO)
    show.clip("stops", "rest", lambda: scene(mass=1), 1, knocking.END, true_to=TRUE_TO)
    show.clip("pops", "sunk", lambda: scene(low=SUNK), 1, POP_END, true_to=TRUE_TO)
    show.clip("topples", "tower", lambda: knocking.tower(end=TOWER_END), 1, TOWER_END, obj="Ball", true_to=ROUGH)
    with show.second_scene():  # what flies away here must not make the picture of all the rest small
        show.clip("falls", "rest", lambda: scene((), "CONVEX_HULL", "CONVEX_HULL", 1), 1, FALL_END, true_to=ROUGH)
        show.clip("shot", "rest", lambda: scene(ramp="CONVEX_HULL", ball="CONVEX_HULL", mass=1), 1, SHOT_END, true_to=ROUGH)
    show.write(path, stiff=True)


# --- Proofs -----------------------------------------------------------------------------------------------------------


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad, tower = proofs.good, proofs.bad, knocking.tower
    floor, ramp, apart, saved, stands, falls, lies, fits = (check["label"] for check in lesson["checks"])
    not_yet = ("This can be seen only",)
    tower()
    good("the tower of the last hint")
    bpy.context.scene.frame_set(60)
    good("in the middle of the fall")
    for what, options in {
        "one column of six": {"wide": 1, "high": 6},
        "nine small crates": {"wide": 3, "high": 3, "size": 0.4},
        "five high, beside the middle, a heavier ball": {"high": 5, "mass": 20, "at": (0.2, 0.4)},
        "a ball of 6 kg": {"mass": 6},
        "crates with the Shape Box, 150 frames": {"shape": "BOX", "end": 150},
        "a ball with the Shape Convex Hull": {"ball_shape": "CONVEX_HULL"},
    }.items():
        tower(**options)
        good(what)
    tower(baked=False)
    bad("everything right, and not saved", saved, stands, falls, lies, fits, silent=not_yet)
    knocking.play(TOWER_END)
    bad("played to the end, and not saved", saved, stands, falls, lies, fits, silent=not_yet)
    tower(baked=False, mass=1)
    bad("a light ball before the bake", saved, stands, falls, lies, fits, silent=not_yet)
    tower(mass=1)
    bad("a light ball", falls)
    tower(passive=("Ramp",))
    bad("the floor is Active", floor, stands, lies)
    tower(ramp_shape="CONVEX_HULL")
    bad("the ramp without its hollow", ramp, falls)
    tower(baked=False)
    bpy.data.objects["Floor"].rigid_body.collision_shape = "SPHERE"
    bad("the Shape of the ball on the floor", floor, saved, stands, falls, lies, fits, silent=not_yet)
    tower(gap=-0.05)
    bad("crates in each other", apart, stands)
    tower(gap=0.2)
    bad("crates in the air", stands)
    tower(at=(2, 0))
    bad("a tower beside the way", falls)
    tower(high=2)
    bad("four crates", apart, saved, stands, falls, lies, fits, silent=not_yet)
    tower(end=250)
    bad("250 frames", fits)
    tower(shape="SPHERE")
    bad("crates that roll like balls", lies)
    _things, crates, _ball = tower(baked=False)
    for crate in crates:
        crate.rigid_body.type = "PASSIVE"
    bad("crates that are Passive", saved, stands, falls, lies, fits, silent=not_yet)
    _things, crates, _ball = tower(baked=False)
    knocking.bake(crates, TOWER_END)
    bad("the ball was left out of the bake", saved, stands, falls, lies, fits, silent=not_yet)
    tower()
    bpy.context.scene.frame_end = 250
    bad("End was changed after the bake", fits)
    baked()
    bad("the wall of the steps", apart, saved, stands, falls, lies, fits, silent=not_yet)
    return proofs


def places(frame: int) -> dict:
    bpy.context.scene.frame_set(frame)
    graph = bpy.context.evaluated_depsgraph_get()
    return {obj.name: obj.evaluated_get(graph).matrix_world.translation.copy() for obj in bpy.data.objects if obj.type == "MESH"}


def moved(end: int) -> dict:
    """How far each body is from its first place after playing up to a frame."""
    before = places(1)
    knocking.play(end)
    return {name: (place - before[name]).length for name, place in places(end).items()}


def prove_facts(_lesson):
    lines = []
    scene((), "CONVEX_HULL", "CONVEX_HULL", 1)
    far = moved(40)
    if min(far.values()) < 1:
        common.fail(f"in step 4 not everything falls: {far}")
    scene(ramp="CONVEX_HULL", ball="CONVEX_HULL", mass=1)
    lines.append(f"step 6: with Convex Hull the ball is {moved(20)['Ball']:.0f} m away after 20 frames")
    scene(mass=1)
    far = moved(knocking.END)
    if max(far[name] for name in STONE_NAMES) > 0.1 or far["Ball"] < 1.5:
        common.fail(f"in step 9 the wall must stand: {far}")
    scene()
    before = moved(20)
    far = moved(knocking.END)
    down = sum(far[name] > 0.15 for name in STONE_NAMES)
    if down < 7 or max(before[name] for name in STONE_NAMES) > 0.01:
        common.fail(f"in step 11 the wall must stand first and break then: {before}, {far}")
    lines.append(f"step 11: the wall stands for 20 frames, then {down} of {STONES} stones fall")
    scene(low=SUNK)
    far = moved(16)
    if far[STONE_NAMES[-1]] < 0.15:
        common.fail(f"in step 12 the stone must be thrown out: {far}")
    lines.append(f"step 12: the stone is {far[STONE_NAMES[-1]]:.2f} m away before the ball is there")
    things = baked()
    left = sorted(obj.name for obj in things if obj.rigid_body)
    lines.append(facts.expect("bodies after the bake", left, ["Floor", "Ramp"]))
    lines += prove_file()
    return lines


def prove_file():
    """What the export of step 18 puts into the file, and what it is with All Actions."""
    from blearn import hit_rules

    lines = []
    with tempfile.TemporaryDirectory() as folder:
        for what, options, count in (("with NLA Strips and All Actions", {}, 225), ("without them", {"bake_anim_use_nla_strips": False, "bake_anim_use_all_actions": False}, 1)):
            path = str(Path(folder) / "wall.fbx")
            bpy.ops.export_scene.fbx(filepath=path, object_types={"MESH"}, apply_scale_options="FBX_SCALE_ALL", **options)
            clips = hit_rules._Moves(path).clips
            lines.append(facts.expect(f"clips in the file {what}", len(clips), count))
        lines.append(facts.expect("its name and how many objects move in it", [(name, len({part for part, _channel in clip})) for name, clip in clips.items()], [("Scene", STONES + 1)]))
    return lines


def prove_steps(lesson):
    """Does the steps with Blender's own operators, and compares the Timeline, the selection and the panels of each."""
    step, shown = animating.Following(lesson, PARTS), panels.Follow(lesson)
    objects, scene_now = bpy.data.objects, bpy.context.scene

    def at(name, settings=None):
        if "timeline" in step.steps[name]:
            step.at(name)
        if settings is None:
            shown.seen(name)

    at("s1")
    scene_now.frame_end = knocking.END
    at("s2")
    facts.expect("what is selected after loading", sorted(obj.name for obj in bpy.context.selected_objects), sorted(PARTS.values()))
    knocking.add_bodies([objects[name] for name in PARTS.values()])  # in this order the stones land as in the pictures
    bpy.context.view_layer.objects.active = objects["Ball"]
    at("s3")
    at("s4")
    for name, part, setting, value in (("s5", "Floor", "type", "PASSIVE"), ("s6", "Ramp", "type", "PASSIVE"), ("s7", "Ramp", "collision_shape", "MESH"), ("s8", "Ball", "collision_shape", "SPHERE")):
        facts.click(objects[part])
        setattr(objects[part].rigid_body, setting, value)
        at(name)
    at("s9")
    objects["Ball"].rigid_body.mass = 10
    at("s10")
    at("s11")
    facts.click(objects[STONE_NAMES[-1]])
    before = objects[STONE_NAMES[-1]].location.copy()
    objects[STONE_NAMES[-1]].location.z -= SUNK
    at("s12")
    objects[STONE_NAMES[-1]].location = before
    for name in ("s13", "s14", "s15"):
        at(name)
    facts.click(objects["Ball"])
    knocking.bake([objects[name] for name in PARTS.values()], knocking.END)
    at("s16")
    at("s17")
    window = next(one for one in lesson["steps"] if one["id"] == "s18")
    panels.assert_panel(window, "step s18", {"bake_anim_use_nla_strips": False, "bake_anim_use_all_actions": False})
    shown._left.discard("s18")
    at("s18", {})
    scene_now.frame_set(knocking.END)
    at("s19")
    return [step.done(), shown.done()]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, knocking.starter, export, lambda lesson: [*prove_steps(lesson), *prove_checks(lesson), *prove_facts(lesson)], {}, limits=(80_000, 0), near=0.03)
