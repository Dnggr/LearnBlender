"""Small scenes for the tests, built without operators where possible."""

import bmesh
import bpy

# Same slab as the 2-03 starter file: cut lines at x = +-0.85 and y = +-0.45.
XS = (-1.0, -0.85, 0.85, 1.0)
YS = (-0.6, -0.45, 0.45, 0.6)
SLAB_BOTTOM = 0.7
SLAB_TOP = 0.8
CORNERS = ((-1, -1), (1, -1), (1, 1), (-1, 1))


def reset():
    """Start from an empty scene, in Object Mode."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_leg(bm, corner):
    """Extrude one bottom corner face down to z = 0. `corner` is an item of CORNERS."""
    face = next(
        f
        for f in bm.faces
        if all(
            abs(v.co.z - SLAB_BOTTOM) < 1e-4
            and v.co.x * corner[0] > 0.8
            and v.co.y * corner[1] > 0.4
            for v in f.verts
        )
    )
    foot = bmesh.ops.extrude_discrete_faces(bm, faces=[face])["faces"][0]
    for vert in foot.verts:
        vert.co.z = 0.0


def make_table(
    legs=4, name="Table", location=(0, 0, 0), rotation_z=0.0, scale=(1, 1, 1)
):
    """One connected all-quad mesh: the slab plus `legs` legs extruded out of it."""
    bm = bmesh.new()
    bottom, top = (
        [[bm.verts.new((x, y, z)) for y in YS] for x in XS]
        for z in (SLAB_BOTTOM, SLAB_TOP)
    )
    for i in range(3):
        for j in range(3):
            for grid in (bottom, top):
                bm.faces.new(
                    (grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1])
                )
    for i in range(3):
        for j in (0, 3):
            bm.faces.new((bottom[i][j], bottom[i + 1][j], top[i + 1][j], top[i][j]))
            bm.faces.new((bottom[j][i], bottom[j][i + 1], top[j][i + 1], top[j][i]))
    for corner in CORNERS[:legs]:
        add_leg(bm, corner)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = add_object(name, mesh)
    obj.location = location
    obj.rotation_euler.z = rotation_z
    obj.scale = scale
    bpy.context.view_layer.update()  # refreshes matrix_world
    return obj


def add_object(name, data=None):
    """Link a new object to the scene. No data makes an Empty."""
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj
