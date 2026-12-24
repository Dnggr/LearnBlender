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


# Which top faces to pull up, by the x and y of their centre.
BACKRESTS = {
    "edge": lambda x, y: y > 0.45,
    "middle": lambda x, y: y > 0.45 and abs(x) < 0.85,
    "edge and side": lambda x, y: y > 0.45 or x > 0.85,
    "both edges": lambda x, y: abs(y) > 0.45,
}


def add_backrest(bm, faces="edge", height=0.6):
    """Extrude some top faces straight up. `faces` is a key of BACKRESTS."""
    centers = {
        f: f.calc_center_median()
        for f in bm.faces
        if all(abs(v.co.z - SLAB_TOP) < 1e-4 for v in f.verts)
    }
    strip = [f for f, at in centers.items() if BACKRESTS[faces](at.x, at.y)]
    # Without the edges, the old faces would stay behind inside the bench.
    edges = {edge for face in strip for edge in face.edges}
    raised = bmesh.ops.extrude_face_region(bm, geom=[*strip, *edges])["geom"]
    for vert in (item for item in raised if isinstance(item, bmesh.types.BMVert)):
        vert.co.z += height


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


def make_bench(
    legs=4, backrest="edge", name="Bench", location=(0, 0, 0), rotation_z=0.0
):
    """A table with a backrest: a key of BACKRESTS, or "none"."""
    obj = make_table(legs, name, location, rotation_z)
    if backrest != "none":
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        add_backrest(bm, backrest)
        bm.to_mesh(obj.data)
        bm.free()
    return obj


def add_object(name, data=None):
    """Link a new object to the scene. No data makes an Empty."""
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def make_battlements(edges, raised, name="Wall", rotation_z=0.0, heights=None):
    """A wall cut into strips at each x in `edges`, with the strips in `raised` pulled up 0.2 m.

    `heights` maps a raised strip to another height.
    """
    bm = bmesh.new()
    rows = [
        [bm.verts.new((x, y, z)) for y, z in ((-0.1, 0), (0.1, 0), (0.1, 0.9), (-0.1, 0.9))]
        for x in edges
    ]
    tops = []
    for a, b in zip(rows, rows[1:]):
        for i in range(4):
            j = (i + 1) % 4
            face = bm.faces.new((a[i], b[i], b[j], a[j]))
            if i == 2:
                tops.append(face)
    for end in (rows[0], rows[-1]):
        bm.faces.new(end)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    height_at = {tops[index].calc_center_median().x: (heights or {}).get(index, 0.2) for index in raised}
    strips = [tops[index] for index in raised]
    # Strips next to each other rise as one part, as they do with E.
    edges = {edge for face in strips for edge in face.edges}
    lifted = bmesh.ops.extrude_face_region(bm, geom=[*strips, *edges])["geom"]
    for face in (item for item in lifted if isinstance(item, bmesh.types.BMFace)):
        for vert in face.verts:
            vert.co.z = 0.9 + height_at[face.calc_center_median().x]
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = add_object(name, mesh)
    obj.rotation_euler.z = rotation_z
    bpy.context.view_layer.update()  # refreshes matrix_world
    return obj


# The three faces on the front of the 2-04 starter file, as bottom and top z.
BOARD_CELLS = ((0.0, 0.5), (0.5, 1.2), (1.2, 2.0))


def make_board(
    panels=3, depth=0.06, thickness=0.1, name="Board", location=(0, 0, 0), rotation_z=0.0
):
    """A tall board, 0.9 by 0.1 by 2, with the front faces inset and pushed in, from the top down.

    `thickness` is the width of the border round each panel. `depth` is one
    number, or one for each panel. A negative one makes a panel stick out.
    """
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        x, y, z = vert.co
        vert.co = (x * 0.9, y * 0.1, z * 2 + 1)
    for _bottom, height in BOARD_CELLS[:-1]:
        geometry = [*bm.verts, *bm.edges, *bm.faces]
        bmesh.ops.bisect_plane(bm, geom=geometry, plane_co=(0, 0, height), plane_no=(0, 0, 1))
    front = [face for face in bm.faces if face.normal.y < -0.99]
    front.sort(key=lambda face: -face.calc_center_median().z)
    front = front[:panels]
    if front:
        bmesh.ops.inset_individual(bm, faces=front, thickness=thickness, use_even_offset=True)
    depths = depth if isinstance(depth, tuple) else (depth,) * panels
    for face, pushed in zip(front, depths, strict=True):
        push_in(bm, [face], pushed)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = add_object(name, mesh)
    obj.location = location
    obj.rotation_euler.z = rotation_z
    bpy.context.view_layer.update()  # refreshes matrix_world
    return obj


def push_in(bm, faces, depth):
    """Extrude faces on the front of a board together, into the board."""
    edges = {edge for face in faces for edge in face.edges}
    pushed = bmesh.ops.extrude_face_region(bm, geom=[*faces, *edges])["geom"]
    for vert in (item for item in pushed if isinstance(item, bmesh.types.BMVert)):
        vert.co.y += depth
    bm.normal_update()


def make_half(
    raised=(), name="Half", axis="X", start=0.0, side=1, clip=True, location=(0, 0, 0), rotation_z=0.0
):
    """Half a wall for a Mirror modifier: three strips from x = `start` to 0.6, open towards the middle.

    It is 0.2 deep and 0.9 high. The strips in `raised` are pulled up 0.2 m, counted
    from the middle. Without `clip`, raising the first strip leaves a wall in
    the middle, as an extrude does without Clipping. `axis` holds the axes of
    the modifier, and None leaves the modifier out. `side` -1 builds the half
    on the other side of the middle.
    """
    bm = bmesh.new()
    rows = [
        [bm.verts.new((x, y, z)) for y, z in ((-0.1, 0), (0.1, 0), (0.1, 0.9), (-0.1, 0.9))]
        for x in (start, 0.2, 0.4, 0.6)
    ]
    tops = []
    for a, b in zip(rows, rows[1:]):
        for i in range(4):
            j = (i + 1) % 4
            face = bm.faces.new((a[i], b[i], b[j], a[j]))
            if i == 2:
                tops.append(face)
    bm.faces.new(rows[-1])
    strips = [tops[index] for index in raised]
    edges = {edge for face in strips for edge in face.edges}
    lifted = bmesh.ops.extrude_face_region(bm, geom=[*strips, *edges])["geom"]
    for vert in (item for item in lifted if isinstance(item, bmesh.types.BMVert)):
        vert.co.z += 0.2
    if clip:
        walls = [face for face in bm.faces if all(abs(vert.co.x - start) < 1e-6 for vert in face.verts)]
        bmesh.ops.delete(bm, geom=walls, context="FACES")
    for vert in bm.verts:
        vert.co.x *= side
    # An open mesh has no inside, so the faces are turned by hand: the highest one must face up.
    bm.normal_update()
    if max(bm.faces, key=lambda face: face.calc_center_median().z).normal.z < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = add_object(name, mesh)
    if axis is not None:
        mirror = obj.modifiers.new("Mirror", "MIRROR")
        mirror.use_axis = [letter in axis for letter in "XYZ"]
    obj.location = location
    obj.rotation_euler.z = rotation_z
    bpy.context.view_layer.update()  # refreshes matrix_world
    return obj
