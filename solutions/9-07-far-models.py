"""Makes the light copies and the collision model of lesson 9-07 as the steps do, exports them, proves the checks and writes the shapes.

Run it with `node scripts/run-blender.mjs solutions/9-07-far-models.py`, then `npm run sync`.
"""

import json
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector, noise

sys.path.insert(0, str(Path(__file__).resolve().parent))

import animating  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import shipping  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "9-07-far-models"
STONE = {"color": "#8C8A84", "roughness": 0.9}
MOSS = {"color": "#5E7345", "roughness": 1.0}
PILLAR_AT = (-5, 0, 0)
TRIANGLES = 300
FILE = "rock.fbx"
OWN_FILE = "pillar.fbx"
APART = 2.5
HALF, FAR = 0.5, 0.15



def thinned(bm, triangles: int):
    """Flat sides and small bumps in as many triangles as the model shall have."""
    mesh = bpy.data.meshes.new("Dense")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Dense", mesh)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("Decimate", "DECIMATE")
    mod.ratio = triangles / sum(len(face.vertices) - 2 for face in mesh.polygons)
    done = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(obj)
    bm = bmesh.new()
    bm.from_mesh(done)
    for vert in bm.verts:
        vert.co = [round(value, 3) for value in vert.co]
    return bm


def mossy(obj):
    """Moss on what looks up, in a second slot."""
    obj.data.materials.append(studio._material("Moss", *MOSS.values()))
    top = max(vert.co.z for vert in obj.data.vertices)
    for face in obj.data.polygons:
        face.material_index = int(face.normal.z > 0.8 and face.center.z > 0.45 * top)
    return obj


def add_rock(name="Rock"):
    """A boulder of about 2 meters: a ball with flat sides cut off and bumps."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1)
    cuts = [((0.8, -0.5, 0.35), 0.78), ((-0.7, -0.65, 0.2), 0.74), ((0.1, 0.9, 0.3), 0.8), ((-0.35, 0.1, 0.93), 0.66), ((0.55, 0.3, 0.8), 0.76), ((-0.9, 0.4, 0.1), 0.82), ((0.2, -0.95, -0.1), 0.84)]
    for vert in bm.verts:
        at = vert.co.copy()
        for way, far in cuts:
            way = Vector(way).normalized()
            over = at.dot(way) - far
            if over > 0:
                at -= way * over * 0.93
        at += vert.co * (0.3 * noise.noise(vert.co * 1.3 + Vector((4, 1, 7))) + 0.07 * noise.noise(vert.co * 4.3))
        vert.co = at.x * 1.1, at.y * 0.95, max(at.z, -0.45) + 0.45
    obj = animating.made(name, thinned(bm, TRIANGLES), STONE)
    return mossy(obj)


def add_pillar(name="Pillar", at=PILLAR_AT):
    """A broken pillar on a square foot. The break is a slope with teeth."""
    bm = bmesh.new()
    profile = [(0.44, 0.22), (0.46, 0.28), (0.44, 0.34), (0.34, 0.42), (0.32, 1.1), (0.3, 1.8)]
    sides = 16
    animating.rings(bm, profile, sides)
    bm.verts.ensure_lookup_table()
    top = [vert for vert in bm.verts if abs(vert.co.z - 1.8) < 1e-5]
    for vert in top:
        vert.co.z += 0.14 * vert.co.x / 0.3 + 0.12 * noise.noise(Vector((vert.co.x * 3, vert.co.y * 3, 2)))
    for vert in bm.verts:
        if 0.5 < vert.co.z < 1.7:
            vert.co.x += 0.02 * noise.noise(vert.co * 4)
            vert.co.y += 0.02 * noise.noise(vert.co * 4 + Vector((3, 3, 3)))
    animating.box(bm, (-0.55, -0.55, 0), (0.55, 0.55, 0.22))
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.subdivide_edges(bm, edges=[edge for edge in bm.edges if edge.calc_length() > 0.33 and all(vert.co.z < 0.221 and abs(vert.co.x) > 0.5 for vert in edge.verts)], cuts=1)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    obj = animating.made(name, bm, STONE)
    obj.location = at
    return mossy(obj)


def starter():
    common.reset_scene()
    return [add_rock(), add_pillar()]


# The steps, with the operators of the keys.


def shown_triangles(obj) -> int:
    seen = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    return sum(len(face.vertices) - 2 for face in seen.polygons)


def copy_beside(name: str):
    """Shift + D, Y, 2.5, Enter, then F2."""
    with facts.in_viewport():
        bpy.ops.object.duplicate_move(TRANSFORM_OT_translate={"value": (0, APART, 0), "constraint_axis": (False, True, False)})
    obj = bpy.context.object
    obj.name = name
    return obj


def make_levels(obj, name: str, seen, half=HALF, far=FAR):
    """Steps 4 to 15 on a model: two lighter copies and the collision model, all in one place in the end."""
    obj.name = f"{name}_LOD0"
    facts.click(obj)
    seen("s4")
    light = copy_beside(f"{name}_LOD1")
    seen("s5")
    bpy.ops.object.modifier_add(type="DECIMATE")
    seen("s6")
    light.modifiers["Decimate"].ratio = half
    bpy.context.view_layer.update()
    seen("s7")
    least = copy_beside(f"{name}_LOD2")
    least.modifiers["Decimate"].ratio = far
    bpy.context.view_layer.update()
    seen("s8")
    seen("s9")
    shell = copy_beside(f"{name}_Collider")
    seen("s10")
    bpy.ops.object.modifier_apply(modifier="Decimate")
    seen("s11")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.convex_hull()
    seen("s12")
    bpy.ops.object.mode_set(mode="OBJECT")
    seen("s13")
    levels = [obj, light, least]
    for one in levels:
        one.select_set(True)
    seen("s14")
    with facts.in_viewport():
        bpy.ops.object.location_clear()
    bpy.context.view_layer.update()
    seen("s15")
    return [*levels, shell]


def rock_done(seen=lambda _key: None):
    starter()
    return make_levels(bpy.data.objects["Rock"], "Rock", seen)


def pillar_done(half=HALF, far=FAR):
    rock_done()
    for obj in bpy.context.selected_objects:
        obj.hide_set(True)
    pillar = bpy.data.objects["Pillar"]
    return make_levels(pillar, "Pillar", lambda _key: None, half, far)


# The shapes for the site. A copy that is not lighter yet has other faces than the lighter one, so it is a part of its own.

SHAPE_AFTER = {"start": None, "copied": "s5", "half": "s7", "levels": "s8", "shell": "s11", "hull": "s13", "together": "s15"}
PARTS = {"rock": "Rock_LOD0", "heavy": "Rock_Heavy", "half": "Rock_LOD1", "far": "Rock_LOD2", "shell": "Rock_Shell", "hull": "Rock_Collider", "pillar": "Pillar"}


class Stop(Exception):
    pass


def frozen(key):
    """The scene after a step, each object with the mesh that its modifiers make, and under the name of its part."""

    def until(now):
        if now == key:
            raise Stop

    try:
        rock_done(until) if key else starter()
    except Stop:
        pass
    if bpy.context.object and bpy.context.object.mode == "EDIT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    for obj in list(bpy.context.scene.objects):
        obj.data = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        obj.modifiers.clear()
    bpy.data.objects.remove(bpy.data.objects["Pillar"])
    if key is None:
        bpy.data.objects["Rock"].name = "Rock_LOD0"
    if key == "s5":
        bpy.data.objects["Rock_LOD1"].name = "Rock_Heavy"
    if key == "s11":
        bpy.data.objects["Rock_Collider"].name = "Rock_Shell"
    rounded()


def rounded():
    """Full centimeters are fine for a picture, and the file is a fifth smaller."""
    for obj in bpy.context.scene.objects:
        for vert in obj.data.vertices:
            vert.co = [round(value, 2) for value in vert.co]


def only(*keep):
    def stage():
        frozen("s15")
        for obj in list(bpy.context.scene.objects):
            if obj.name not in keep:
                bpy.data.objects.remove(obj)

    return stage


def pillar_alone():
    common.reset_scene()
    add_pillar(at=(0, 0, 0))
    rounded()


# A part that comes or goes grows out of a point at its own place, not at the center of the world.
FOLDED_AT = {("start", "heavy"): 1, ("half", "heavy"): 1, ("copied", "half"): 1, ("half", "far"): 2, ("levels", "shell"): 3, ("hull", "shell"): 3, ("shell", "hull"): 3}


def fold(build: dict):
    for (shape, part), number in FOLDED_AT.items():
        vertices = {vertex for look in ("stone", "moss") for face in build["groups"][f"{part}_{look}"] for vertex in build["faces"][face]}
        flat = build["shapes"][shape]
        if any(flat[3 * vertex + axis] for vertex in vertices for axis in range(3)):
            common.fail(f"{part} is not folded in {shape}")
        for vertex in vertices:
            flat[3 * vertex + 1] = number * APART


def export(path):
    stages = {shape: (lambda key=key: frozen(key)) for shape, key in SHAPE_AFTER.items()}
    stages |= {"distant": only("Rock_LOD2"), "bumper": only("Rock_LOD0", "Rock_Collider"), "pillar": pillar_alone}
    parts = {}
    for group, name in PARTS.items():
        parts[f"{group}_stone"] = (name, lambda _at, _normal, slot: slot == 0)
        parts[f"{group}_moss"] = (name, lambda _at, _normal, slot: slot == 1)
    shipping.export(path, stages, parts, {f"{group}_moss": MOSS for group in PARTS}, apart=["pillar"])
    # Seven models in ten shapes are mostly parts that are folded to a point. Written as 0 and not as 0.0, they take half the room.
    build = json.loads(path.read_text())
    fold(build)
    build["shapes"] = {shape: [int(value) if value == int(value) else value for value in flat] for shape, flat in build["shapes"].items()}
    for looks in build["paints"].values():
        looks["*"] = {"color": STONE["color"], "metallic": 0, "roughness": STONE["roughness"]}
    path.write_text(json.dumps(build, separators=(",", ":"), sort_keys=True))


# The proofs.


def prove(lesson):
    return [*prove_steps(lesson), *prove_checks(lesson), *prove_facts(lesson), shipping.prove_window(lesson, {"use_selection": True, **shipping.PROP})]


def prove_steps(lesson):
    """The selection, the shape, the number of triangles and the Modifiers tab of each step are what Blender has then."""
    steps = {step["id"]: step for step in lesson["steps"]}
    # Those of the export window are proven by `prove_window`, and those of Unity can't be.
    panel = panels.Follow({"steps": [step if step.get("panel", {}).get("tab") == "Modifiers" else {"id": step["id"]} for step in lesson["steps"]]})
    models = {"s4": "start", "s5": "copied", "s6": "copied", "s7": "half", "s8": "levels", "s9": "levels", "s10": "shell", "s11": "shell", "s12": "hull", "s13": "hull", "s14": "hull", "s15": "together"}
    counts = {}

    def seen(key):
        step = steps[key]
        if step["model"] != models[key]:
            common.fail(f"step {key} shows {step['model']}, and Blender is at {models[key]}")
        # The part of the page that stands for each object now.
        names = {
            "rock_lod0": "Rock_LOD0",
            ("rock_heavy" if step["model"] == "copied" else "rock_lod1"): "Rock_LOD1",
            "rock_lod2": "Rock_LOD2",
            ("rock_shell" if step["model"] == "shell" else "rock_collider"): "Rock_Collider",
        }
        if step["mode"] == "object":
            common.assert_objects_selected(step, names, f"step {key}")
        elif (step["active"], step["select"]) != ("rock_collider", ["hull_stone", "hull_moss"]):
            common.fail(f"step {key} is in Edit Mode with other parts than the collision model")
        if bpy.context.mode == "OBJECT":
            counts[key] = shown_triangles(bpy.context.object)
        panel.seen(key)

    rock_done(seen)
    said = {"s7": f"{counts['s7']}", "s8": f"{counts['s8']}", "s13": f"{counts['s13']} triangles"}
    for key, words in said.items():
        studio.said(steps[key]["text"], words)
    studio.said(steps["s3"]["text"], f"{counts['s4']}")
    return [f"steps {', '.join(models)} have the selection of Blender, and the triangles in the text are {said}", panel.done()]


def pillar_places() -> list:
    """The corners by which the check knows the pillar: its foot and its broken end."""
    common.reset_scene()
    return [[round(value, 3) for value in vert.co] for vert in add_pillar().data.vertices if vert.co.z < 0.001 or vert.co.z > 1.85]


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    checks = {check["rule"]: check for check in lesson["checks"]}
    known = checks["corners_in_place"]["places"]
    if known != pillar_places():
        common.fail(f"the check knows the pillar by other corners: {pillar_places()}")
    lighter, near, far, place, stands, scale = "Each level", "LOD1 looks", "LOD2 looks", "All four have", "The pillar stands", "The scale"
    convex, wraps, beside, holds, fresh = "The collision model is", "The collision model fits", "pillar.fbx is", "The file holds", "The file is up to date"
    names = [f"Pillar_{end}" for end in ("LOD0", "LOD1", "LOD2", "Collider")]
    no_file = "No file"

    with shipping.folder() as ship:

        def made(**ratios):
            objects = pillar_done(**ratios)
            return dict(zip(names, objects))

        def sent(only=names, **settings):
            ship(OWN_FILE, only, **{**shipping.PROP, **settings})

        def replaced(name, bm):
            """Another mesh in an object, as when somebody builds that model by hand."""
            obj = bpy.data.objects[name]
            obj.modifiers.clear()
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(obj.data)
            bm.free()
            return obj

        made()
        sent()
        good("the pillar as in the last hint")
        sent(apply_scale_options="FBX_SCALE_NONE", bake_space_transform=False)
        good("with the first settings of the export window")
        made(half=0.4, far=0.1)
        sent()
        good("with other ratios")
        objects = made()
        for obj in objects.values():
            facts.click(obj)
            for modifier in list(obj.modifiers):
                bpy.ops.object.modifier_apply(modifier=modifier.name)
        sent()
        good("with the modifiers applied")
        made()
        bm = bmesh.new()
        animating.box(bm, (-0.55, -0.55, 0), (0.55, 0.55, 2.0))
        replaced("Pillar_Collider", bm)
        sent()
        good("a box as the collision model")

        rock_done()
        ship(None)
        bad("the rock of the steps", *(check["label"] for check in lesson["checks"][:-2]), holds, fresh, silent=("No object", no_file, "No file"))

        made()
        ship(None)
        bad("no export", beside, holds, fresh, silent=no_file)
        sent(None)
        bad("everything exported", holds)
        sent(use_mesh_modifiers=False)
        bad("Apply Modifiers off", fresh)
        sent()
        bpy.data.objects["Pillar_LOD2"].modifiers["Decimate"].ratio = 0.12
        bad("changed after the export", fresh)

        made(half=0.8)
        sent()
        bad("LOD1 too heavy", lighter)
        made()["Pillar_LOD2"].modifiers["Decimate"].ratio = 0.02
        sent()
        bad("LOD2 too light", far)
        objects = made()
        objects["Pillar_LOD1"].location.y = APART
        sent()
        bad("one level left beside the others", place)
        objects = made()
        for obj in objects.values():
            obj.location = PILLAR_AT
        sent()
        bad("the pillar never sent to the center", stands)
        objects = made()
        for obj in objects.values():
            obj.scale = (1.2, 1.2, 1.2)
        sent()
        bad("made larger and not applied", scale)
        objects = made()
        for vert in objects["Pillar_LOD1"].data.vertices:
            vert.co.x *= 1.3
        sent()
        bad("LOD1 stretched", near)

        objects = made()
        bm = bmesh.new()
        bm.from_mesh(objects["Pillar_LOD2"].evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
        replaced("Pillar_Collider", bm)
        sent()
        bad("no Convex Hull", convex)
        made()
        bm = bmesh.new()
        animating.box(bm, (-0.9, -0.9, 0), (0.9, 0.9, 2.2))
        replaced("Pillar_Collider", bm)
        sent()
        bad("a box that is far too large", wraps)
        made()
        bm = bmesh.new()
        animating.box(bm, (-0.3, -0.3, 0), (0.3, 0.3, 1.9))
        replaced("Pillar_Collider", bm)
        sent()
        bad("a box around the shaft only", wraps)
    return proofs


def prove_facts(lesson):
    keys = facts.Keys()
    starter()
    decimate = bpy.data.objects["Rock"].modifiers.new("Decimate", "DECIMATE")
    settings = bpy.ops.export_scene.fbx.get_rna_type().properties
    return [
        facts.expect("the name of the modifier and its first Ratio", (decimate.name, decimate.decimate_type, decimate.ratio), ("Decimate", "COLLAPSE", 1.0)),
        facts.expect("Mesh > Convex Hull", "Convex Hull" in facts.menu_rows("VIEW3D_MT_edit_mesh"), True),
        facts.expect("Object > Clear", "Location" in facts.menu_rows("VIEW3D_MT_object_clear"), True),
        facts.expect("Shift + D and Alt + G", [keys.on("Object Mode", "D", shift=True), keys.on("Object Mode", "G", alt=True)], [["object.duplicate_move"], ["object.location_clear"]]),
        facts.expect("Home", "view3d.view_all" in keys.on("3D View", "HOME"), True),
        facts.expect("Statistics is off in a new file", bpy.types.View3DOverlay.bl_rna.properties["show_stats"].default, False),
        facts.expect("Apply Modifiers starts", settings["use_mesh_modifiers"].default, True),
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, prove, {}, limits=(80_000, 0), near=0.02)
