"""Does the steps of lesson 11-03 in Blender: a twisted post and a bent arch become an iron gate. Proves the checks of the exercise.

Run it with `node scripts/run-blender.mjs solutions/11-03-simple-deform.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common
import facts
import panels
import recording
import studio
from replay import cut, press

LESSON_ID = "11-03-simple-deform"
# Lighter than the iron of 11-01, so that the twist shows.
IRON = "#5B6068"
NAMES = {"post": "Post", "bar": "Bar", "post2": "Post.001"}
# How long the bar is: half of a circle with a radius of 1 m.
LONG = 3.1416


def block(name, low, high, place=(0, 0, 0), color=IRON):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for vert in bm.verts:
        vert.co = [low[axis] if vert.co[axis] < 0 else high[axis] for axis in range(3)]
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = place
    if color:
        mesh.materials.append(bpy.data.materials.get("Iron") or studio._material("Iron", color, 0.5))
    return obj


def starter():
    common.reset_scene()
    return [
        block("Post", (-0.1, -0.1, 0), (0.1, 0.1, 2), (-1, 0, 0)),
        block("Bar", (0, -0.07, -0.07), (LONG, 0.07, 0.07), (-1.6, 1.4, 0.07)),
    ]


def loops(rec, name):
    recording.edit()
    long = max(range(3), key=lambda axis: bpy.context.object.dimensions[axis])
    cut(int(rec.number(name, r"[Tt]ype (\d+)")), lambda edge: abs(edge.verts[0].co[long] - edge.verts[1].co[long]) > 1)
    # In a window the points of the loops stay selected.
    bpy.ops.mesh.select_mode(type="VERT")


def do_steps(lesson):
    rec = recording.Recorder(lesson, NAMES)
    facts.load_starter(lesson)
    post, bar = bpy.data.objects["Post"], bpy.data.objects["Bar"]
    rec.skip("s1").step("s2")
    facts.click(post)
    rec.step("s3")
    twist = recording.add_modifier("SIMPLE_DEFORM")
    rec.step("s4")
    twist.deform_axis = "Z"
    rec.step("s5")
    twist.angle = math.radians(rec.number("s6", r"type (360)"))
    rec.step("s6")
    loops(rec, "s7")
    rec.step("s7")
    recording.leave()
    rec.step("s8")
    twist.limits = rec.says("s9", r"type (0\.25)", r"and (0\.75)")
    twist.angle = math.radians(rec.number("s9", r"Angle to (180)"))
    rec.step("s9")
    taper = recording.add_modifier("SIMPLE_DEFORM")
    taper.deform_method = "TAPER"
    taper.deform_axis = "Z"
    taper.factor = rec.number("s10", r"type (-0\.3)")
    rec.step("s10")
    taper.deform_method = "STRETCH"
    rec.step("s11")
    taper.deform_method = "TAPER"
    facts.click(bar)
    rec.step("s12")
    loops(rec, "s13")
    recording.leave()
    rec.step("s13")
    bend = recording.add_modifier("SIMPLE_DEFORM")
    bend.deform_method, bend.deform_axis = "BEND", "Z"
    bend.angle = math.radians(rec.number("s14", r"type (180)"))
    rec.step("s14")
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY")
    rec.step("s15")
    press("R", "X", rec.number("s16", r"type (-90)"))
    rec.step("s16")
    bar.location = rec.says("s17", r"type (0) beside X", r"(0) beside Y", r"(3) beside Z")
    rec.step("s17")
    facts.click(post)
    press("Shift + D", "X", rec.number("s18", r"type (2) and"))
    rec.step("s18", "s19", "s20")
    return rec


def horn(sides=8, wide=0.3, tall=1.2, cuts=11, name="Horn"):
    """A cylinder on the floor with its origin at its foot, as Origin to 3D Cursor leaves it."""
    bm = bmesh.new()
    rings = [[bm.verts.new((wide / 2 * math.cos(k * math.tau / sides), wide / 2 * math.sin(k * math.tau / sides), tall * level / (cuts + 1))) for k in range(sides)] for level in range(cuts + 2)]
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    for below, above in zip(rings, rings[1:]):
        for k in range(sides):
            bm.faces.new((below[k], below[(k + 1) % sides], above[(k + 1) % sides], above[k]))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def deform(obj, method, amount, axis, **own):
    modifier = obj.modifiers.new("SimpleDeform", "SIMPLE_DEFORM")
    modifier.deform_method, modifier.deform_axis = method, axis
    if method in ("TWIST", "BEND"):
        modifier.angle = math.radians(amount)
    else:
        modifier.factor = amount
    for name, value in own.items():
        setattr(modifier, name, value)
    return modifier


def built(taper=-0.8, bend=100, axis="Y", **own):
    common.reset_scene()
    obj = horn(**own)
    if taper:
        deform(obj, "TAPER", taper, "Z")
    if bend:
        deform(obj, "BEND", bend, axis)
    bpy.context.view_layer.update()
    return obj


def export(path):
    global recorded
    lesson = common.load_lesson(LESSON_ID)
    recorded = do_steps(lesson)
    obj = built()
    obj.data.materials.append(studio._material("Bone", "#CDBF9F", 0.6))
    recorded.names = {"horn": "Horn"}
    recorded.keep("horn")
    recorded.names = NAMES | {"horn": "Horn"}
    recorded.export(path, {"Iron": {"color": IRON, "metallic": 0.2, "roughness": 0.5}, "Bone": "#CDBF9F"}, apart=["horn"])


def apply_all(obj):
    facts.click(obj)
    for modifier in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=modifier.name)


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    THIN, BEND, LOOPS, FOOT, LONG_, CROSS, LIGHT, SCALE = "It ends in a thin", "It bends to one", "It has enough loops", "Its foot stands", "It is long", "No faces pass", "It is light", "Its scale is 1"
    built()
    good("the horn of the last hint")
    built(axis="X", bend=-120)
    good("bent the other way on X")
    built(sides=4, wide=0.25)
    good("a square one")
    built(sides=12, cuts=20, bend=170, tall=2)
    good("a large one, bent by 170 degrees")
    apply_all(built())
    good("all modifiers applied")
    obj = built()
    deform(obj, "TWIST", 180, "Z")
    obj.modifiers.move(2, 0)
    good("twisted first, then tapered and bent")
    obj = built(taper=-0.95)
    obj.location = (3, 2, 0)
    good("away from the middle, with a sharp tip")
    obj = built()
    obj.modifiers[1].show_in_editmode = True
    facts.click(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    good("checked in Edit Mode")
    obj = built(cuts=5)
    smooth = obj.modifiers.new("Subdivision", "SUBSURF")
    smooth.levels, smooth.subdivision_type = 1, "SIMPLE"
    obj.modifiers.move(2, 0)
    good("fewer loops and a Subdivision Surface in front")
    built(bend=60)
    good("bent by 60 degrees")

    obj = built(cuts=5)
    obj.modifiers.new("Subdivision", "SUBSURF").levels = 1
    obj.modifiers.move(2, 0)
    bad("a Subdivision Surface that makes the foot round", THIN, FOOT)
    common.reset_scene()
    starter()
    bad("the bars of the steps", *[check["label"] for check in lesson["checks"]])
    built(bend=0)
    bad("not bent", BEND)
    built(taper=0)
    bad("not tapered", THIN)
    built(cuts=0)
    bad("no loops", BEND, LOOPS)
    built(cuts=2)
    bad("2 loops", LOOPS)
    built(axis="Z")
    bad("bent on its own long axis", BEND)
    built(bend=25)
    bad("hardly bent", BEND)
    built(bend=300)
    bad("rolled up", THIN, BEND, FOOT)
    obj = built()
    for vert in obj.data.vertices:
        vert.co.z -= 0.6
    obj.location.z = 0.6
    bad("the origin in the middle", THIN, FOOT)
    obj = built()
    obj.modifiers.move(1, 0)
    bad("bent first and tapered after that", LOOPS, BEND)
    built(taper=0.8)
    bad("tapered to the wrong end", THIN)
    built(wide=0.6, tall=1)
    bad("a short thick one", LONG_)
    built(sides=64, cuts=60)
    bad("far too dense", LIGHT)
    obj = built()
    obj.location.z = 0.3
    bad("it floats", FOOT)
    obj = built(wide=0.6, tall=2.4)
    obj.scale = (0.5, 0.5, 0.5)
    bad("a scale of its own", SCALE)
    built(taper=-1.4)
    bad("tapered through the tip", THIN, CROSS)
    return proofs


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [recorded.line(), *prove_checks(lesson)], {}, near=0.03)
