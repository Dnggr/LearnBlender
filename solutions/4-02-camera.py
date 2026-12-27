"""Places the camera of lesson 4-02 as the steps do, renders each step, proves the checks and exports the shapes.

Run it with `node scripts/run-blender.mjs solutions/4-02-camera.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "4-02-camera"
WIDE, HIGH = (1920, 1080), (1080, 1350)

# What the learner types: Location, Rotation and Focal Length, and for the exercise the F-Stop.
PLACE, TURN = (2, -3.6, 1.8), (74, 0, 29)
FAR, LONG, F_STOP = 20, 85, 0.8
# Where a learner may have turned the view, for the step that brings the camera there.
LOOKED, LOOKED_TURN = (-2.7, -3.7, 1.3), (81, 0, -36)
HERO = {"location": (1.1, -2, 0.2), "rotation": (100, 0, 29), "lens": 35.0}
HERO_F_STOP = 1.4

PAINTS = {"brazier": "#8A8F98", "crate": "#9A6A40", "small_crate": "#9A6A40", "camera": "#4A4D55", "key": "#F2C078", "fill": "#7FA8E8", "rim": "#F2F2F2"}


def starter():
    common.reset_scene()
    made = [studio.add_brazier(), studio.add_backdrop(), *studio.add_crates(), *studio.add_three_lamps()]
    bpy.context.view_layer.update()
    return made


def shot(location=PLACE, rotation=TURN, lens=50.0, size=WIDE, f_stop=None):
    """The scene with the camera of a step."""
    starter()
    studio.set_world("#000000", 0)
    camera = studio.add_camera(location, rotation, lens)
    render = bpy.context.scene.render
    render.resolution_x, render.resolution_y = size
    if f_stop:
        camera.data.dof.use_dof = True
        camera.data.dof.focus_object = bpy.data.objects["Brazier"]
        camera.data.dof.aperture_fstop = f_stop
    bpy.context.view_layer.update()
    return camera


def new_camera(location=(0, 0, 0)):
    """Add > Camera as in the window: the new camera looks in the direction of the view, which is that of a new file here."""
    no_camera()
    with facts.in_viewport():
        bpy.ops.object.camera_add()
    camera = bpy.context.object
    camera.location = location
    bpy.context.view_layer.update()
    return camera


def hero():
    return shot(**HERO, size=HIGH, f_stop=HERO_F_STOP)


def no_camera():
    starter()
    studio.set_world("#000000", 0)
    render = bpy.context.scene.render
    render.resolution_x, render.resolution_y = WIDE


STAGES = {
    "start": no_camera,
    "new": new_camera,
    "placed": lambda: new_camera(PLACE),
    "aimed": shot,
    "looked": lambda: shot(LOOKED, LOOKED_TURN),
    "short_lens": lambda: shot(lens=FAR),
    "long_lens": lambda: shot(lens=LONG),
    "portrait": lambda: shot(lens=LONG, size=HIGH),
    "hero": hero,
}


def picture(make, size):
    """A render at half the size of the page's picture, which is enough there."""

    def run():
        make()
        return {"size": [side // 2 for side in size]}

    return run


RENDERS = {
    "aimed": picture(shot, WIDE),
    "looked": picture(STAGES["looked"], WIDE),
    "short_lens": picture(STAGES["short_lens"], WIDE),
    "long_lens": picture(STAGES["long_lens"], WIDE),
    "portrait": picture(STAGES["portrait"], HIGH),
    "blur": picture(lambda: shot(lens=LONG, size=HIGH, f_stop=F_STOP), HIGH),
    "hero": picture(hero, HIGH),
}


def assert_text(lesson) -> str:
    text = " ".join(step["text"] for step in lesson["steps"])
    place, turn = studio.in_list("Location", PLACE), studio.in_list("Rotation", TURN)
    studio.listed(lesson, "s4", place)
    studio.listed(lesson, "s5", turn)
    studio.listed(lesson, "s7b", place, turn)
    studio.listed(lesson, "s10", studio.in_list("Resolution", HIGH))
    studio.said(text, f"{FAR} mm", f"{LONG} mm", f"F-Stop to {F_STOP}")
    last = lesson["hints"][2]
    studio.said(last, studio.axes("Location", HERO["location"]), studio.axes("Rotation", HERO["rotation"]))
    studio.said(last, f"Focal Length to {HERO['lens']:g} mm", f"F-Stop to {HERO_F_STOP}", str(HIGH[0]), str(HIGH[1]))
    return "the steps and the last hint say every number of the camera"


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad

    hero()
    good("the exercise as the last hint does it")
    bpy.context.scene.camera.name = "Hero"
    good("with another name for the camera")
    # The same picture from the other side, and a little closer with a shorter lens.
    shot((-1.1, -2, 0.2), (100, 0, -29), 35, HIGH, 2.8)
    good("from the left")
    camera = shot((0.9, -1.7, 0.15), (103, 0, 28), 30, HIGH, 1.4)
    good("closer with 30 mm")
    camera.data.dof.focus_object = None
    camera.data.dof.focus_distance = 2
    good("with a Focus Distance in place of an object")

    shot(lens=LONG, size=HIGH, f_stop=F_STOP)
    bad("the picture of the steps", "The camera looks up", "The lens is")
    no_camera()
    results = common.run_checks(bpy.context, lesson)
    proofs.append(f"the starter alone: {common.summarize(results)[0]} of {len(results)} checks pass")
    if common.summarize(results)[0] > 1:
        common.fail(proofs[-1])
    hero()
    bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = WIDE
    bad("still a wide picture", "The picture is", "The whole brazier")
    hero().location.z = -0.5
    bad("a camera under the floor", "The whole brazier", "Nothing stands")
    hero().data.dof.use_dof = False
    bad("without blur", "The brazier is sharp")
    camera = hero()
    camera.data.dof.focus_object = bpy.data.objects["Crate"]
    bad("sharp at the crate", "The brazier is sharp")
    camera = hero()
    camera.location = (3.3, -6, 0.2)
    camera.rotation_euler.x = math.radians(93)
    bad("too far away", "The whole brazier", "The camera looks up")
    hero()
    bpy.data.objects["Crate"].location = (0.75, -1.35, 0)
    bad("a crate in the way", "Nothing stands")
    return proofs


def prove_panels(lesson) -> str:
    """The Properties editor in the steps is what Blender has after them."""

    def tall(thirds=False, focus=False, f_stop=None):
        def scene():
            camera = shot(lens=LONG, size=HIGH, f_stop=f_stop)
            facts.click(camera)
            camera.data.show_composition_thirds = thirds
            if focus:
                camera.data.dof.use_dof, camera.data.dof.focus_object = True, bpy.data.objects["Brazier"]

        return scene

    return panels.assert_panels(
        lesson,
        {
            "s1b": no_camera,
            "s8": lambda: facts.click(shot(lens=FAR)),
            "s9": lambda: facts.click(shot(lens=LONG)),
            "s10": tall(),
            "s11": tall(thirds=True),
            "s12": tall(focus=True),
            "s13": tall(f_stop=F_STOP),
        },
    )


def prove_facts():
    keys = facts.Keys()
    proofs = [
        facts.expect("Numpad 0", keys.on("3D View", "NUMPAD_0"), ["view3d.view_camera"]),
        facts.expect("Ctrl + Numpad 0", keys.on("3D View", "NUMPAD_0", ctrl=True), ["view3d.object_as_camera"]),
        facts.expect("Ctrl + Alt + Numpad 0", keys.on("3D View", "NUMPAD_0", ctrl=True, alt=True), ["view3d.camera_to_view"]),
        facts.expect("Add > Camera", "Camera" in facts.menu_rows("VIEW3D_MT_add"), True),
        facts.expect("View > Align View", "Align Active Camera to View" in facts.menu_rows("VIEW3D_MT_view_align"), True),
        facts.expect("View > Cameras", facts.menu_rows("VIEW3D_MT_view_cameras")[:2], ["Set Active Object as Camera", "Active Camera"]),
    ]
    code = (facts.SCRIPTS / "startup/bl_ui/properties_data_camera.py").read_text()
    for what, piece in (
        ("Data tab: Lens", 'bl_label = "Lens"'),
        ("Data tab: Depth of Field", 'bl_label = "Depth of Field"'),
        ("Data tab: Focus on Object", 'text="Focus on Object"'),
        ("Data tab: Composition Guides", 'bl_label = "Composition Guides"'),
        ("under Viewport Display", 'bl_parent_id = "DATA_PT_camera_display"'),
        ("F-Stop is in Aperture", 'bl_label = "Aperture"'),
    ):
        proofs.append(facts.expect(what, piece in code, True))
    code = (facts.SCRIPTS / "startup/bl_ui/space_view3d.py").read_text()
    proofs.append(facts.expect("View tab: Lock, Camera to View", 'col.prop(view, "lock_camera", text="Camera to View")' in code, True))
    # Add needs the 3D view here. Without it, a new camera looks straight down and is not the active one.
    added = new_camera()
    proofs.append(facts.expect("a new camera", (added.name, tuple(added.location), added.data.lens), ("Camera", (0, 0, 0), 50)))
    proofs.append(facts.expect("the first camera is the active one at once", bpy.context.scene.camera == added, True))
    turned = [[round(math.degrees(angle)) for angle in added.rotation_euler]]
    with facts.in_viewport():
        view = bpy.context.region_data
        seen = [[round(math.degrees(angle)) for angle in view.view_rotation.to_euler()]]
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.object.camera_add()
        turned.append([round(math.degrees(angle)) for angle in bpy.context.object.rotation_euler])
        seen.append([round(math.degrees(angle)) for angle in view.view_rotation.to_euler()])
        proofs.append(facts.expect("a new camera is turned like the view of a new file, and like the front view", turned, seen))
        proofs.append(facts.expect("and stays it after a second one", bpy.context.scene.camera == added, True))
        kinds = []
        for _press in range(2):
            bpy.ops.view3d.view_camera()
            kinds.append(view.view_perspective == "CAMERA")
        proofs.append(facts.expect("Numpad 0 goes into the camera, and again out of it", kinds, [True, False]))
    keys = facts.Keys()
    presses = [keys.on("3D View", "NUMPAD_0", ctrl=True), keys.on("3D View", "NUMPAD_0", ctrl=True, alt=True)]
    proofs.append(facts.expect("Ctrl + Numpad 0 and Ctrl + Alt + Numpad 0", presses, [["view3d.object_as_camera"], ["view3d.camera_to_view"]]))
    proofs.append(facts.expect("the menu View: Align Active Camera to View", 'text="Align Active Camera to View"' in code, True))
    proofs.append(facts.expect("F-Stop of a new camera", round(added.data.dof.aperture_fstop, 3), 2.8))
    return proofs


studio.write_lesson_files(
    LESSON_ID,
    starter,
    lambda path: studio.export_studio(
        path, STAGES, {"key": "Key", "fill": "Fill", "rim": "Rim"}, PAINTS, extra={"crate": "Crate", "small_crate": "Small Crate"}
    ),
    lambda lesson: [assert_text(lesson), *prove_checks(lesson), prove_panels(lesson), *prove_facts()],
    RENDERS,
)
