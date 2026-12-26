"""Makes the brazier of lesson 8-01 ready for Unity as the steps do, exports it, proves the checks and writes the shapes.

Run it with `node scripts/run-blender.mjs solutions/8-01-fbx-export.py`, then `npm run sync`.
"""

import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import animator  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import shipping  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "8-01-fbx-export"
SMALL, PLACE = 0.5, Vector((0.9, 0.7, 0))
CRATE = (-0.7, -0.3)
# The learner's own brazier: lower and wider.
OWN = (1.2, 1.2, 0.75)
FILE = "brazier.fbx"


def forgotten():
    """The brazier as somebody left it: not at the center, with a scale of 0.5 and its origin in its middle."""
    obj = shipping.brazier()
    middle = max(vert.co.z for vert in obj.data.vertices) / 2
    obj.data.transform(Matrix.Scale(1 / SMALL, 4) @ Matrix.Translation((0, 0, -middle)))
    obj.scale = (SMALL,) * 3
    obj.location = PLACE + Vector((0, 0, middle))
    shipping.crate(place=CRATE)
    bpy.context.view_layer.update()
    return obj


def scale_applied():
    obj = forgotten()
    facts.click(obj)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj


def origin_below():
    """Steps 4 to 6, with the operators of the keys: the cursor to the underside, and the origin to the cursor."""
    obj = scale_applied()
    low = min(vert.co.z for vert in obj.data.vertices)
    bpy.ops.object.mode_set(mode="EDIT")
    with facts.in_viewport():
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
        for face in obj.data.polygons:
            face.select = face.normal.z < -0.9 and abs(face.center.z - low) < 1e-4
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.view3d.snap_cursor_to_selected()
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    bpy.context.view_layer.update()
    return obj


def ready():
    obj = origin_below()
    with facts.in_viewport():
        bpy.ops.object.location_clear()
    bpy.context.view_layer.update()
    return obj


def marked(make):
    def stage():
        shipping.add_origin(make())

    return stage


def own(**_options):
    return shipping.brazier(OWN)


STAGES = {"start": marked(forgotten), "foot": marked(origin_below), "ready": marked(ready), "unity": shipping.brazier, "own": own}
PARTS = {
    "under": ("Brazier", lambda _at, normal, _slot: False),
    "iron": ("Brazier", lambda _at, _normal, slot: slot == 0),
    "rim": ("Brazier", lambda _at, _normal, slot: slot == 1),
    "embers": ("Brazier", lambda _at, _normal, slot: slot == 2),
    "crate": "Test Crate",
    "origin": "Origin",
}


def parts():
    """The groups. The underside is the lowest face of the brazier, which looks down."""
    common.reset_scene()
    low = min(face.center.z for face in forgotten().data.polygons)
    return {**PARTS, "under": ("Brazier", lambda at, normal, _slot: normal.z < -0.9 and at.z < low + 1e-3)}


def export(path):
    looks = {name: {"color": color, "roughness": roughness} for name, (color, roughness) in zip(("iron", "rim", "embers"), studio.PAINTS.values())}
    shipping.export(path, STAGES, parts(), {**looks, "under": looks["iron"], "crate": {"color": "#8A5A32"}, "origin": shipping.ORIGIN})


def starter():
    common.reset_scene()
    forgotten()
    return [bpy.data.objects["Brazier"], bpy.data.objects["Test Crate"]]


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    inside = ("The file holds", "The file is up to date")
    steps = {step["id"]: step for step in lesson["steps"]}
    for number, make in (("s2", scale_applied), ("s3", scale_applied), ("s6", origin_below), ("s7", ready)):
        common.reset_scene()
        make()
        print(" ", common.assert_objects_selected(steps[number], {"brazier": "Brazier", "crate": "Test Crate"}, f"step {number}"))
    with shipping.folder() as ship:
        common.reset_scene()
        ready()
        ship(FILE, ["Brazier"])
        good("the brazier of the steps")
        common.reset_scene()
        own()
        ship(FILE)
        good("the brazier of the picture, alone in its file")
        ship(FILE, ["Brazier"], **shipping.PROP)
        good("with the settings of the next lesson")
        ship("prop.fbx", ["Brazier"])
        bad("another name", "brazier.fbx is", *inside, silent="No file")
        ship(None)
        bad("no export", "brazier.fbx is", *inside, silent="No file")
        common.reset_scene()
        ready()
        ship(FILE)
        bad("everything exported", "The file holds")
        bpy.data.objects["Brazier"].data.transform(Matrix.Scale(1.5, 4))
        bpy.data.objects["Brazier"].data.update()
        bad("changed after the export", "The file holds", "The file is up to date")
        common.reset_scene()
        obj = own()
        ship(FILE, ["Brazier"])
        obj.modifiers.new("Bevel", "BEVEL").width = 0.005
        bpy.context.view_layer.update()
        bad("a bevel after the export", "The file is up to date")
        common.reset_scene()
        scale_applied()
        ship(FILE, ["Brazier"])
        bad("the origin in the middle", "It stands on its origin")
        common.reset_scene()
        forgotten()
        ship(FILE, ["Brazier"])
        bad("nothing prepared", "The scale is applied", "It stands on its origin")
    return proofs


def prove_facts(lesson):
    keys = facts.Keys()
    common.reset_scene()
    obj = scale_applied()
    low = min(vert.co.z for vert in obj.data.vertices)
    under = [face for face in obj.data.polygons if face.normal.z < -0.9 and abs(face.center.z - low) < 1e-4]
    export_menu = facts.menu_rows("TOPBAR_MT_file_export")
    return [
        animator.assert_transforms(lesson),
        facts.expect("the export menu has FBX", "FBX (.fbx)" in export_menu, True),
        facts.expect("how many faces the underside has", len(under), 3),
        facts.expect("3 and Ctrl + Numpad 7", [keys.on("Mesh", "THREE"), keys.on("3D View", "NUMPAD_7", ctrl=True)], [["mesh.select_mode"], ["view3d.view_axis"]]),
        facts.expect("View > Viewpoint", "Bottom" in facts.menu_rows("VIEW3D_MT_view_viewpoint"), True),
        facts.expect("the snap menu", "Cursor to Selected" in facts.menu_rows("VIEW3D_MT_snap"), True),
        facts.expect("Object > Clear", "Location" in facts.menu_rows("VIEW3D_MT_object_clear"), True),
        facts.expect("Alt + G and Ctrl + A", [keys.on("Object Mode", "G", alt=True), keys.on("Object Mode", "A", ctrl=True)], [["object.location_clear"], ["VIEW3D_MT_object_apply"]]),
        facts.expect("the button of the export window", bpy.ops.export_scene.fbx.get_rna_type().name, "Export FBX"),
        facts.expect("its first settings", [bpy.ops.export_scene.fbx.get_rna_type().properties[name].name for name in ("use_selection", "object_types")], ["Selected Objects", "Object Types"]),
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson), shipping.prove_window(lesson, {"use_selection": True})], {}, limits=(80_000, 0), near=0.02)
