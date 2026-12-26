"""Paints the weights of the fire fighter of lesson 6-03, proves the checks and exports the lesson.

Run it with `node scripts/run-blender.mjs solutions/6-03-weight-painting.py`, then `npm run sync`.
"""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bones  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import rigging  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "6-03-weight-painting"
BOOTS, FACE = rigging.BOOTS, rigging.FACE
TOE_UP = ("Foot.L", "X", -35)


def most_four():
    """Weights > Limit Total alone. After it some points have less than 1 in all."""
    facts.click(bpy.data.objects["Fighter"])
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_limit_total(limit=4)
    bpy.ops.object.mode_set(mode="OBJECT")


def scene(boots=(), face=False, clean=False):
    body = rigging.add_body()
    rig = rigging.add_rig()
    rigging.bind(body, rig)
    for name in boots:
        rigging.paint(body, name, *BOOTS[name])
    if face:
        rigging.paint(body, "Head", *FACE)
    if clean == "limited":
        most_four()
    elif clean:
        rigging.clean_weights(body, rig)
    return rig


def turned(turns, **options):
    rig = scene(**options)
    for turn in turns:
        rigging.turn(rig, *turn)
    return rig


DONE = {"boots": tuple(BOOTS), "clean": True}
STAGES = {
    "rest": scene,
    "toe": lambda: turned([TOE_UP]),
    # Weight Paint opens with the group of points that was the active one. That is the last one that binding made.
    "blue": scene,
    "map": scene,
    "red": lambda: scene(boots=tuple(BOOTS)),
    "stiff": lambda: turned([TOE_UP], boots=tuple(BOOTS)),
    "shin": lambda: scene(boots=tuple(BOOTS)),
    "limited": lambda: scene(boots=tuple(BOOTS), clean="limited"),
    "knee": lambda: scene(**DONE),
    "own": lambda: turned([("Flame", "X", 35), ("Head", "Z", 25), TOE_UP, ("Upper Leg.L", "X", -25)], face=True, **DONE),
}
WEIGHTS = {"blue": "Foot.R", "map": "Foot.L", "red": "Foot.L", "stiff": "Foot.L", "shin": "Lower Leg.L", "limited": "Lower Leg.L", "knee": "Lower Leg.L"}


def export(path):
    rigging.export_rig(path, STAGES, list(rigging.PARENTS), weights=WEIGHTS)


def starter():
    common.reset_scene()
    rigging.with_names(scene())
    return [bpy.data.objects[name] for name in ("Fighter", "Rig")]


def exercise(change=None, **options):
    common.reset_scene()
    rig = scene(**{**DONE, "face": True, **options})
    if change:
        change(bpy.data.objects["Fighter"])
    bpy.context.view_layer.update()
    return rig


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    rig = exercise()
    good("boots and face are red")
    facts.click(bpy.data.objects["Fighter"])
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    good("in Weight Paint")
    bpy.ops.object.mode_set(mode="OBJECT")
    rigging.turn(rig, "Head", "Z", 40)
    bpy.context.view_layer.update()
    good("with the head turned")
    exercise(boots=("Foot.L",))
    bad("Mirror was off, so only the left boot is red", "The right boot")
    exercise(face=False)
    bad("the face was forgotten", "The face")

    def six(body):
        point = max(body.data.vertices, key=lambda vert: vert.co.x).index
        for group in body.vertex_groups:
            group.remove([point])
        for name in ("Hand.L", "Lower Arm.L", "Upper Arm.L", "Shoulder.L", "Chest"):
            body.vertex_groups[name].add([point], 0.2, "REPLACE")

    exercise(six)
    bad("one point follows five bones", "No point follows more")

    exercise(lambda body: body.vertex_groups["Hand.L"].add([max(body.data.vertices, key=lambda vert: vert.co.x).index], 0.5, "REPLACE"))
    bad("weights that do not add up to 1", "The weights of each")
    return proofs


def by_hand(lesson):
    """The steps on the starter file. Only the paint is not a stroke of the brush: every point that it must reach gets its weight."""
    walk = bones.Walk(lesson, STAGES, {"fighter": "Fighter"}, weights=WEIGHTS)
    facts.load_starter(lesson)
    body, rig = bpy.data.objects["Fighter"], bpy.data.objects["Rig"]
    tools = bpy.context.scene.tool_settings
    walk.step("shows its name")
    facts.click(rig)
    bones.tab("POSE")
    walk.step()
    bones.pick_pose(rig, "Foot.L")
    walk.step("Foot.L")
    walk.step()
    bones.turn(*TOE_UP[1:])
    walk.step("then X, type -35")
    bpy.ops.pose.rot_clear()
    walk.step("Alt + R")
    bones.tab("OBJECT")
    facts.click(rig)
    bones.add_with_shift(body)
    walk.step()
    bones.tab("WEIGHT_PAINT")
    walk.step()

    def show(bone):
        """Alt + Left Click on a bone: it is selected, and its group of points is the active one."""
        bones.pick_pose(rig, bone)
        body.vertex_groups.active_index = body.vertex_groups[bone].index

    show("Foot.L")
    walk.step("Hold Alt and click Foot.L")
    tools.use_auto_normalize = True
    walk.step("Auto Normalize")
    body.use_mesh_mirror_x = True
    walk.step()
    walk.step("Weight to 1", "Strength to 1")
    for name, box in BOOTS.items():
        rigging.paint(body, name, *box)
    walk.step()
    bones.turn(*TOE_UP[1:])
    walk.step("then X, type -35")
    bpy.ops.pose.rot_clear()
    walk.step("Alt + R")
    show("Lower Leg.L")
    walk.step("click Lower Leg.L")
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    walk.step("Limit Total", "Limit is 4", "All Groups")
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    walk.step("Normalize All", "All Groups", "turn off Lock Active")
    walk.step()
    return walk.end()


def prove_facts(_lesson):
    keys = facts.Keys()
    common.reset_scene()
    rig = scene()
    body = bpy.data.objects["Fighter"]
    counts = [len([1 for entry in vert.groups if entry.weight > 1e-4]) for vert in body.data.vertices]
    heel = max(entry.weight for vert in body.data.vertices if vert.co.z < 0.01 and vert.co.y > 0.05 for entry in vert.groups if body.vertex_groups[entry.group].name == "Lower Leg.L")
    lines = [
        f"after binding: {sum(count > 4 for count in counts)} points follow more than 4 bones, at most {max(counts)}; the heel follows Lower Leg.L with {heel:.2f}",
        facts.expect("Alt + Left Click in Weight Paint", keys.on("Weight Paint", "LEFTMOUSE", alt=True), ["view3d.select"]),
        facts.expect("what Weights has", [row for row in facts.menu_rows("VIEW3D_MT_paint_weight") if row in ("Normalize All", "Mirror", "Limit Total")], ["Normalize All", "Mirror", "Limit Total"]),
    ]
    facts.click(body)
    lines += [
        facts.expect("the panel with Auto Normalize", (bpy.types.VIEW3D_PT_tools_weightpaint_options.bl_label, "DEFAULT_CLOSED" in bpy.types.VIEW3D_PT_tools_weightpaint_options.bl_options), ("Options", True)),
        facts.expect("Limit and Lock Active at the start", (bpy.ops.object.vertex_group_limit_total.get_rna_type().properties["limit"].default, bpy.ops.object.vertex_group_normalize_all.get_rna_type().properties["lock_active"].default), (4, True)),
    ]
    tools = bpy.context.scene.tool_settings
    lines.append(facts.expect("Auto Normalize is off at the start", tools.use_auto_normalize, False))
    # Edit Mode: Vertex Groups > Assign, with Auto Normalize.
    low, high = BOOTS["Foot.L"]
    for vert in body.data.vertices:
        vert.select = all(a <= value <= b for a, value, b in zip(low, vert.co, high))
    for edge in body.data.edges:
        edge.select = all(body.data.vertices[index].select for index in edge.vertices)
    for face in body.data.polygons:
        face.select = all(body.data.vertices[index].select for index in face.vertices)
    tools.use_auto_normalize, tools.vertex_group_weight = True, 1.0
    body.vertex_groups.active_index = body.vertex_groups["Foot.L"].index
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.object.vertex_group_assign()
    bpy.ops.object.mode_set(mode="OBJECT")
    sums = {round(sum(entry.weight for entry in vert.groups), 3) for vert in body.data.vertices if vert.select}
    lines.append(facts.expect("Assign with Auto Normalize leaves only this bone", sums, {1.0}))
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_mirror(use_topology=False)
    left = body.vertex_groups["Foot.L"].index
    kept = min(sum(entry.weight for entry in vert.groups if entry.group == left) for vert in body.data.vertices if vert.co.x > 0 and vert.co.z < 0.155)
    lines.append(facts.expect("Weights > Mirror takes the paint away from the left boot, so the lesson warns of it", round(kept, 3), 0.0))
    bpy.ops.object.mode_set(mode="OBJECT")
    return lines


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), by_hand(lesson), *prove_facts(lesson)], {}, limits=(900_000, 0), near=0.02)
