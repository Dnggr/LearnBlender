"""Shared by the solution scripts: scene setup, exports, and proof that a lesson works.

Every assert_* function ends the run with exit code 1 and a readable report.
"""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

EXTENSION = Path(__file__).resolve().parent.parent / "extension"
if str(EXTENSION) not in sys.path:
    sys.path.insert(0, str(EXTENSION))

from blearn.checker import run_checks, summarize  # noqa: E402


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def load_lesson(lesson_id: str) -> dict:
    path = repo_root() / "lessons" / f"{lesson_id}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def fail(message: str):
    print(f"FAILED: {message}", file=sys.stderr, flush=True)
    raise SystemExit(1)


def reset_scene():
    """Start from an empty scene, in Object Mode."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def export_glb(path: Path, objects: list):
    """Write only the given objects to a binary glTF file, Y up."""
    path.parent.mkdir(parents=True, exist_ok=True)
    for obj in bpy.context.view_layer.objects:
        obj.select_set(obj in objects)
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_cameras=False,
        export_lights=False,
        export_animations=False,
    )


def save_starter(path: Path, objects: list):
    """Write a .blend holding only the given objects and the data they use.

    It has no scene, so the extension appends the objects from it. Writing it as
    a library also leaves no .blend1 backup behind.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.data.libraries.write(str(path), set(objects), compress=True)


def keep_if_same(path: Path, old: bytes | None) -> bool:
    """Put the old starter file back when the new one holds the same objects.

    Blender writes different bytes on every run, which would make the extension
    zip look out of date after a run that changed nothing.
    """
    if old is None:
        return False
    new = path.read_bytes()
    described = _describe_starter(path)
    path.write_bytes(old)
    if _describe_starter(path) == described:
        return True
    path.write_bytes(new)
    return False


def _describe_starter(path: Path) -> list:
    """Everything a learner gets from a starter file, in a form that can be compared."""
    with bpy.data.libraries.load(str(path), link=False) as (source, target):
        target.objects = source.objects
        names = list(source.objects)

    def rounded(values):
        return tuple(round(value, 5) for value in values)

    described = []
    for name, obj in zip(names, target.objects, strict=True):
        mesh = obj.data
        shaders = [slot.node_tree.nodes["Principled BSDF"] for slot in mesh.materials]
        described.append(
            (
                name,
                [rounded(row) for row in obj.matrix_basis],
                [rounded(vert.co) for vert in mesh.vertices],
                [(*face.vertices, face.material_index) for face in mesh.polygons],
                [rounded(slot.diffuse_color) for slot in mesh.materials],
                [rounded(shader.inputs["Base Color"].default_value) for shader in shaders],
                [round(shader.inputs["Roughness"].default_value, 5) for shader in shaders],
            )
        )
    return described


def lesson_models(lesson: dict) -> set[str]:
    """Every model file the lesson shows."""
    return {lesson["goal"]["model"], *(step["model"] for step in lesson["steps"])}


def assert_checks(lesson: dict, expect_failed: list[str]) -> list[dict]:
    """Run the lesson's checks. Exactly the rules in `expect_failed` must fail."""
    results = run_checks(bpy.context, lesson)
    failed = [result["rule"] for result in results if not result["ok"]]
    if sorted(failed) != sorted(expect_failed):
        passed, total = summarize(results)
        lines = [f"{passed}/{total} checks passed, expected to fail: {expect_failed or 'none'}"]
        for result in results:
            mark = "ok  " if result["ok"] else "FAIL"
            lines.append(f"  {mark} {result['rule']}: {result['detail'] or result['label']}")
        fail("\n".join(lines))
    return results


def assert_hotspots_on_surface(lesson: dict, model: str, obj, max_distance: float = 0.05) -> int:
    """Check the hotspots that claim `model`, the file that shows `obj`. Returns how many.

    Each one and its extra pick points must sit on `obj`, or markers float and clicks miss.
    """
    # A hotspot that names no models belongs to the finished one.
    default = [lesson["goal"]["model"]]
    hotspots = [h for h in lesson["hotspots"] if model in h.get("models", default)]
    to_world = obj.matrix_world
    to_local = to_world.inverted()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    problems = []
    for hotspot in hotspots:
        for at in [hotspot["at"], *hotspot.get("also", [])]:
            point = Vector(at)
            found, nearest, _normal, _index = evaluated.closest_point_on_mesh(to_local @ point)
            distance = (to_world @ nearest - point).length if found else float("inf")
            if distance > max_distance:
                problems.append(f"  {hotspot['id']} at {at} is {distance:.3f} m away")
    if problems:
        fail(f"hotspots further than {max_distance} m from the surface of {model}:\n" + "\n".join(problems))
    return len(hotspots)
