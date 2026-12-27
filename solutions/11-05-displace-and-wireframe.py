"""Does the steps of lesson 11-05 in Blender: a ball becomes two rocks, and a cylinder a cage. Proves the checks of the exercise.

Run it with `node scripts/run-blender.mjs solutions/11-05-displace-and-wireframe.py`, then `npm run sync`.
"""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common
import facts
import recording
import studio
from replay import cut, press

LESSON_ID = "11-05-displace-and-wireframe"
STONE, IRON = "#8C8A84", "#5B6068"
NAMES = {"rock": "Rock", "rock2": "Rock.001", "cage": "Cage", "panes": "Panes"}


def ball(name, radius=1.0, fine=1, place=(0, 0, 0)):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=fine, radius=radius, location=place)
    bpy.context.object.name = name
    return bpy.context.object


def drum(name, sides=8, radius=1.0, tall=2.0, place=(0, 0, 0), top="NGON"):
    bpy.ops.mesh.primitive_cylinder_add(vertices=sides, radius=radius, depth=tall, location=place, end_fill_type=top)
    bpy.context.object.name = name
    return bpy.context.object


def box(name, size=1.0, place=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=size, location=place)
    bpy.context.object.name = name
    return bpy.context.object


def starter():
    common.reset_scene()
    rock, cage = ball("Rock"), drum("Cage", place=(-3, 0, 0))
    rock.data.materials.append(studio._material("Stone", STONE, 0.9))
    cage.data.materials.append(studio._material("Iron", IRON, 0.5))
    return [cage, rock]


def subdivide(obj, levels=2, kind="SIMPLE"):
    modifier = obj.modifiers.new("Subdivision", "SUBSURF")
    modifier.subdivision_type, modifier.levels = kind, levels
    return modifier


class Recorder(recording.Recorder):
    """Without Replace Original, Wireframe leaves the faces of the mesh between the bars. The page has those as a part of their own, so the bars stay as they are. And a Subdivision Surface under Displace shows nothing in the window, so the page doesn't have its lines either."""

    def keep(self, shape):
        rock, cage = bpy.data.objects.get("Rock"), bpy.data.objects.get("Cage")
        late = [modifier for modifier in rock.modifiers[1:] if modifier.type == "SUBSURF"] if rock else []
        for modifier in late:
            modifier.show_viewport = False
        panes = cage and any(modifier.type == "WIREFRAME" and not modifier.use_replace for modifier in cage.modifiers)
        if panes:
            wire = cage.modifiers[0]
            both = faces_of(cage)
            wire.use_replace = True
            own = bpy.data.objects.new("Panes", cage.data)
            own.location = cage.location
            bpy.context.scene.collection.objects.link(own)
            if both != faces_of(cage) + len(cage.data.polygons):
                common.fail("without Replace Original there is more than the bars and the faces")
        super().keep(shape)
        for modifier in late:
            modifier.show_viewport = True
        if panes:
            wire.use_replace = False
            bpy.data.objects.remove(own)
        bpy.context.view_layer.update()


def faces_of(obj) -> int:
    bpy.context.view_layer.update()
    return len(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)


def triangles_of(obj) -> int:
    bpy.context.view_layer.update()
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return sum(len(face.vertices) - 2 for face in mesh.polygons)


def do_steps(lesson):
    rec = Recorder(lesson, NAMES)
    facts.load_starter(lesson)
    rock, cage = bpy.data.objects["Rock"], bpy.data.objects["Cage"]
    rec.skip("s1").step("s2")
    facts.click(rock)
    rec.step("s3")
    push = recording.add_modifier("DISPLACE")
    rec.step("s4")
    push.texture = texture = bpy.data.textures.new("Texture", "IMAGE")  # what New makes, as seen in the window
    rec.step("s5")
    texture.type = "CLOUDS"
    texture = push.texture
    rec.step("s6")
    fine = recording.add_modifier("SUBSURF")
    fine.subdivision_type = "SIMPLE"
    fine.levels = int(rec.number("s7", r"type (2)"))
    before = [vert.co.copy() for vert in rock.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices]
    rec.step("s7")
    rock.modifiers.move(1, 0)
    rec.step("s8")
    facts.expect("the points that the texture moves", [len(rock.data.vertices), len(before), int(rec.number("s8", r"moves (\d+) points"))], [12, 242, 242])
    push = rock.modifiers["Displace"]
    push.strength = rec.number("s9", r"type (0\.5)")
    rec.step("s9")
    texture.noise_scale = rec.number("s10", r"type (0\.6)")
    rock.modifiers.active = push
    rec.step("s10")
    push.mid_level = rec.number("s11", r"type (0) and")
    rec.step("s11")
    push.mid_level = rec.number("s12", r"type (0\.5)")
    texture.type = "VORONOI"
    rec.step("s12")
    texture = push.texture
    texture.type = "CLOUDS"
    push.texture_coords = "GLOBAL"
    rec.step("s13")
    press("Shift + D", "Y", rec.number("s14", r"type (3) and"))
    copy = bpy.context.object
    copy.modifiers.active = copy.modifiers["Displace"]
    rec.step("s14")
    light = recording.add_modifier("DECIMATE")
    light.ratio = rec.number("s15", r"type (0\.5)")
    rec.step("s15")
    facts.expect("triangles of the rock and the light one", [triangles_of(rock), triangles_of(copy)], [int(number) for number in rec.says("s15", r"Of (\d+) triangles", r"(\d+) are left")])
    facts.expect("Face Count", faces_of(copy), int(rec.number("s15", r"says (\d+)")))
    bpy.ops.object.convert(target="MESH")
    rec.step("s16")
    facts.click(cage)
    bars = recording.add_modifier("WIREFRAME")
    rec.step("s17")
    bars.thickness = rec.number("s18", r"type (0\.08)")
    rec.step("s18")
    recording.edit()
    cut(1, lambda edge: abs(edge.verts[0].co.z - edge.verts[1].co.z) > 1)
    bpy.ops.mesh.select_mode(type="VERT")
    rec.step("s19")
    top(rec.number("s20", r"type (0\.5)"))
    recording.leave()
    rec.step("s20")
    bars.use_replace = False
    rec.step("s21")
    bars.use_replace = True
    bars.use_even_offset = False
    rec.step("s22")
    bars.use_even_offset = True
    rec.step("s23")
    edges = len(cage.data.edges)
    facts.expect("edges and triangles of the cage", [edges, triangles_of(cage)], [int(number) for number in rec.says("s23", r"(\d+) edges", r"(\d+) triangles in all")])
    facts.expect("triangles of one bar", triangles_of(cage) / edges, rec.number("s23", r"bar of (8) triangles"))
    return rec


def top(deep):
    """Presses 3, clicks the top face and insets it."""
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    mesh = bpy.context.object.data
    max(mesh.polygons, key=lambda face: face.center.z).select = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.inset(thickness=deep)


def displace(obj, strength, size, kind="CLOUDS", middle=0.5, coordinates="LOCAL"):
    modifier = obj.modifiers.new("Displace", "DISPLACE")
    modifier.texture = texture = bpy.data.textures.new("Texture", kind)
    if hasattr(texture, "noise_scale"):
        texture.noise_scale = size
    modifier.strength, modifier.mid_level, modifier.texture_coords = strength, middle, coordinates
    return modifier


def wire(obj, thickness=0.04):
    modifier = obj.modifiers.new("Wireframe", "WIREFRAME")
    modifier.thickness = thickness
    return modifier


def stone(base=None, levels=2, strength=0.15, size=0.2, **own):
    """The stone of the last hint. `base` is what it is made from."""
    obj = base or ball("Stone", 0.3)
    if levels:
        subdivide(obj, levels)
    if strength:
        displace(obj, strength, size, **own)
    return obj


def cage(base=None, thickness=0.04):
    obj = base or ball("Cage", 0.5)
    if thickness:
        wire(obj, thickness)
    return obj


def fresh(with_stone=True, with_cage=True):
    common.reset_scene()
    return (stone() if with_stone else None), (cage() if with_cage else None)


def apply_all(obj):
    facts.click(obj)
    bpy.ops.object.convert(target="MESH")


def export(path):
    global recorded
    lesson = common.load_lesson(LESSON_ID)
    recorded = do_steps(lesson)
    inside, around = fresh()
    for obj, name, color, rough in ((inside, "Stone", STONE, 0.9), (around, "Iron", IRON, 0.5)):
        obj.data.materials.append(studio._material(name, color, rough))
    # The stone has the faces of the rock, so it is the same part of the page.
    recorded.names = {"rock": "Stone", "holder": "Cage"}
    recorded.keep("prize")
    recorded.names = NAMES | {"holder": "Cage"}
    recorded.export(path, {"Stone": {"color": STONE, "roughness": 0.9}, "Iron": {"color": IRON, "metallic": 0.2, "roughness": 0.5}}, apart=["prize"])
    common.shorten(path, "goal")


def joined_bars():
    """A cage without the modifier: 10 upright rods between two rings, joined to one object."""
    import math

    for number in range(10):
        turn = number * math.tau / 10
        drum(f"Rod{number}", sides=6, radius=0.02, tall=1, place=(0.45 * math.cos(turn), 0.45 * math.sin(turn), 0))
    parts = [obj for obj in bpy.context.scene.objects if obj.name.startswith("Rod")]
    for height, wide in ((-0.5, 0.45), (0.5, 0.45), (-0.5, 0.2), (0.5, 0.2)):
        bpy.ops.mesh.primitive_torus_add(major_segments=16, minor_segments=5, major_radius=wide, minor_radius=0.025, location=(0, 0, height))
        parts.append(bpy.context.object)
    for obj in bpy.context.scene.objects:
        obj.select_set(obj in parts)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    bpy.context.object.name = "Cage"
    # The rods were moved, so the joined object has its origin at one side. The scale stays 1.
    return bpy.context.object


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    NAMED, SCALE, ROUGH, CROSS, OPEN, BARS, HOLDS, LIGHT = "Your two", "Both have", "Stone has", "No faces", "You can look", "The bars", "Stone is inside", "Each has"

    fresh()
    good("the stone and the cage of the last hint")
    one, two = fresh()
    apply_all(one)
    apply_all(two)
    good("all modifiers applied")
    common.reset_scene()
    stone(box("Stone", 0.4), levels=3, strength=0.12, size=0.15)
    cage(drum("Cage", 8, 0.5, 1, top="TRIFAN"), 0.05)
    good("a block in a cage with spokes")
    common.reset_scene()
    stone(kind="VORONOI", size=0.3)
    subdivide(cage_base := box("Cage", 1), 1)
    wire(cage_base, 0.06)
    good("Voronoi in a square cage with a cross on each side")
    common.reset_scene()
    stone(ball("Stone", 0.3, 4), levels=0, size=0.25).modifiers.new("Decimate", "DECIMATE").ratio = 0.4
    cage(ball("Cage", 0.5, 2), 0.03)
    good("an Ico Sphere with many faces, made light, in a dense cage")
    common.reset_scene()
    stone()
    joined_bars()
    good("a cage of joined rods and rings, without Wireframe")
    one, two = fresh()
    one.location = two.location = (3, 1, 2)
    good("away from the middle")
    fresh()
    facts.click(bpy.data.objects["Stone"])
    bpy.data.objects["Stone"].modifiers["Displace"].show_in_editmode = True
    bpy.ops.object.mode_set(mode="EDIT")
    good("checked in Edit Mode of the stone, with the modifier shown there")
    common.reset_scene()
    stone(ball("Stone", 0.5), strength=0.3, size=0.5)
    cage(drum("Cage", 12, 0.8, 2, top="TRIFAN"), 0.08)
    good("a larger one, 2 m high")
    common.reset_scene()
    stone(kind="STUCCI", size=0.2)
    cage()
    good("another texture")

    common.reset_scene()
    starter()
    bad("the shapes of the steps", *[check["label"] for check in lesson["checks"]], silent=("No object", "There is no"))
    do_steps(lesson)
    bad("the finished models of the steps", NAMED, SCALE, ROUGH, CROSS, HOLDS, LIGHT)
    bpy.data.objects["Rock"].name = "Stone"
    bad("the same with the right names", HOLDS)
    fresh(with_cage=False)
    bad("no cage", NAMED, SCALE, OPEN, BARS, HOLDS, LIGHT, silent=("No object", "There is no", '"Cage"'))
    common.reset_scene()
    stone(strength=0)
    cage()
    bad("no Displace", ROUGH)
    common.reset_scene()
    stone(levels=0)
    cage()
    bad("too few faces", ROUGH)
    one, _two = fresh()
    one.modifiers.move(1, 0)
    bad("the Subdivision Surface under Displace", ROUGH)
    common.reset_scene()
    stone(strength=0.03)
    cage()
    bad("a Strength that shows nothing", ROUGH)
    common.reset_scene()
    stone(box("Stone", 0.4), levels=3, size=0.05)
    cage()
    bad("a cube whose points all lie where the clouds are middle gray", ROUGH)
    common.reset_scene()
    stone(strength=1)
    cage(ball("Cage", 1.2, 2), 0.05)
    bad("far too much Strength", CROSS)
    _one, two = fresh()
    two.modifiers.clear()
    bad("no Wireframe", OPEN, BARS)
    _one, two = fresh()
    two.modifiers[0].use_replace = False
    bad("Replace Original turned off", OPEN, BARS)
    common.reset_scene()
    stone()
    cage(thickness=0.006)
    bad("bars like threads", BARS)
    common.reset_scene()
    stone()
    cage(ball("Cage", 1), thickness=0.2)
    bad("bars like beams", BARS)
    common.reset_scene()
    stone()
    cage(drum("Cage", 8, 0.5, 1))
    bad("one large hole at the top", HOLDS)
    one, _two = fresh()
    one.location.x = 0.25
    bad("the stone sticks out", HOLDS)
    one, _two = fresh()
    one.location.x = 3
    bad("the stone beside the cage", HOLDS)
    common.reset_scene()
    stone(ball("Stone", 0.12), strength=0.06, size=0.08)
    cage()
    bad("a pebble that falls through", HOLDS)
    common.reset_scene()
    stone()
    cage(drum("Cage", 64, 0.5, 1, top="TRIFAN"), 0.016)
    bad("a cage of 64 sides", LIGHT)
    common.reset_scene()
    stone(levels=3)
    cage()
    bad("a stone with one level more", LIGHT)
    common.reset_scene()
    stone(ball("Stone", 0.6), strength=0.3, size=0.4).scale = (0.5, 0.5, 0.5)
    cage()
    bad("a scale of its own", SCALE)
    _one, two = fresh()
    facts.click(two)
    bpy.ops.object.mode_set(mode="EDIT")
    bad("checked in Edit Mode of the cage", OPEN, BARS, HOLDS)
    return proofs


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [recorded.line(), *prove_checks(lesson)], {}, near=0.03)
