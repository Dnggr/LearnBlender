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
    "short side": lambda x, y: x > 0.85,
    "four posts": lambda x, y: abs(x) > 0.85 and abs(y) > 0.45,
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
    legs=4, backrest="edge", name="Bench", location=(0, 0, 0), rotation_z=0.0, height=0.6, leg_length=None
):
    """A table with a backrest: a key of BACKRESTS, or "none"."""
    obj = make_table(legs, name, location, rotation_z)
    if backrest != "none":
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        add_backrest(bm, backrest, height)
        bm.to_mesh(obj.data)
        bm.free()
    if leg_length:
        for vert in obj.data.vertices:
            if vert.co.z < SLAB_BOTTOM - 1e-4:
                vert.co.z = SLAB_BOTTOM - leg_length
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

    `thickness` is the width of the border around each panel. `depth` is one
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
    """Half a wall for a Mirror modifier: three strips from x = `start` to 0.6, open toward the middle.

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


# The corners of the 2-01 starter block seen from above: front left, front right, back right, back left.
RAMP_CORNERS = ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5))


def make_ramp(moved=(-0.8, -0.8, 0.0, 0.0), name="Ramp", location=(0, 0, 0), rotation_z=0.0):
    """A block of 1 m that stands on the ground, with its top corners moved up or down.

    `moved` is how far each top corner goes, in the order of RAMP_CORNERS.
    """
    bm = bmesh.new()
    bottom = [bm.verts.new((x, y, 0)) for x, y in RAMP_CORNERS]
    top = [bm.verts.new((x, y, 1 + up)) for (x, y), up in zip(RAMP_CORNERS, moved, strict=True)]
    bm.faces.new(bottom[::-1])
    bm.faces.new(top)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((bottom[i], bottom[j], top[j], top[i]))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = add_object(name, mesh)
    obj.location = location
    obj.rotation_euler.z = rotation_z
    bpy.context.view_layer.update()  # refreshes matrix_world
    return obj


# The stone of the 2-06 starter file: 1.2 by 0.8 and 0.4 high, standing on the floor.
BLOCK_SIZE = (1.2, 0.8, 0.4)
# Which edges of the stone to bevel, by the two ends of an edge.
BLOCK_EDGES = {
    "all": lambda a, b: True,
    "none": lambda a, b: False,
    "top": lambda a, b: a.z > 0.39 and b.z > 0.39,
    "front top": lambda a, b: a.z > 0.39 and b.z > 0.39 and a.y < 0 and b.y < 0,
    "upright": lambda a, b: abs(a.z - b.z) > 0.1,
}


def make_block(
    edges="all",
    width=0.1,
    segments=1,
    affect="EDGES",
    name="Block",
    location=(0, 0, 0),
    rotation=(0, 0, 0),
    scale=(1, 1, 1),
):
    """A stone block with some of its edges bevelled as Ctrl + B does. `edges` is a key of BLOCK_EDGES."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        x, y, z = vert.co
        vert.co = (x * BLOCK_SIZE[0], y * BLOCK_SIZE[1], (z + 0.5) * BLOCK_SIZE[2])
    bevel(bm, [edge for edge in bm.edges if BLOCK_EDGES[edges](*(v.co for v in edge.verts))], width, segments, affect)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = add_object(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    obj.scale = scale
    bpy.context.view_layer.update()  # refreshes matrix_world
    return obj


def bevel(bm, edges, width, segments=1, affect="EDGES"):
    """Bevel edges, or with `affect` "VERTICES" their ends, with the settings the tool starts with."""
    geometry = {vert for edge in edges for vert in edge.verts} if affect == "VERTICES" else edges
    if geometry:
        bmesh.ops.bevel(
            bm,
            geom=list(geometry),
            offset=width,
            offset_type="OFFSET",
            segments=segments,
            profile=0.5,
            affect=affect,
            clamp_overlap=False,
        )
    bm.normal_update()


# The heights of the lines around the post that make_post makes, from the floor up.
POST_LOOPS = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)


def add_tube(bm, radius, heights, sides=12):
    """A closed tube around the Z axis with a loop of `sides` edges at each height.

    Each item of `heights` is a height, or a height and a radius of its own. Returns the loops.
    """
    loops = []
    for level in heights:
        z, r = level if isinstance(level, tuple) else (level, radius)
        loop = bmesh.ops.create_circle(bm, segments=sides, radius=r)["verts"]
        for vert in loop:
            vert.co.z = z
        loops.append(loop)
    for low, high in zip(loops, loops[1:]):
        for side in range(sides):
            after = (side + 1) % sides
            bm.faces.new((low[side], low[after], high[after], high[side]))
    bm.faces.new(loops[0][::-1])
    bm.faces.new(loops[-1])
    return loops


def make_post(
    loops=None, cap=1.0, sides=12, name="Post", location=(0, 0, 0), rotation_z=0.0, scale=(1, 1, 1)
):
    """A round post, 0.5 m across and 1 m high, with a loose cap lying on top.

    It is the 2-02 starter file at half its size.

    Six lines run around the post, counted from 0 at the floor. `loops` maps a line to how
    many times wider it is, or to that and a new height. `cap` is how many times wider the
    cap is, or None for a post without one. The cap is a separate part of the same mesh.
    """
    changed = loops or {}
    heights = []
    for number, height in enumerate(POST_LOOPS):
        change = changed.get(number, 1.0)
        times, z = change if isinstance(change, tuple) else (change, height)
        heights.append((z, 0.25 * times))
    bm = bmesh.new()
    add_tube(bm, 0.25, heights, sides)
    if cap is not None:
        add_tube(bm, 0.28 * cap, (1.0, 1.06), sides)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = add_object(name, mesh)
    obj.location = location
    obj.rotation_euler.z = rotation_z
    obj.scale = scale
    bpy.context.view_layer.update()  # refreshes matrix_world
    return obj


def make_box(size=(1, 1, 1), name="Thing", location=(0, 0, 0)):
    """A plain box with its middle at `location`, as Shift + A adds it."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        vert.co = [value * length for value, length in zip(vert.co, size)]
    return _placed(bm, name, location)


def make_cylinder(sides=12, radius=0.4, depth=1.0, top=None, name="Thing", location=(0, 0, 0)):
    """An upright cylinder, or a cut-off cone with another radius at the `top`."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=sides,
        radius1=radius,
        radius2=radius if top is None else top,
        depth=depth,
    )
    return _placed(bm, name, location)


def _placed(bm, name, location):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = add_object(name, mesh)
    obj.location = location
    bpy.context.view_layer.update()  # refreshes matrix_world
    return obj


def bake(obj, matrix):
    """Move the points of the mesh itself, as applying the location, rotation and scale does."""
    obj.data.transform(matrix)
    obj.data.update()


def cut(obj, at, normal):
    """Cut a line around the object."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=at, plane_no=normal)
    bm.to_mesh(obj.data)
    bm.free()


def delete_faces(obj, unwanted):
    """Delete the faces for which `unwanted` is true."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.delete(bm, geom=[face for face in bm.faces if unwanted(face)], context="FACES_ONLY")
    bm.to_mesh(obj.data)
    bm.free()
