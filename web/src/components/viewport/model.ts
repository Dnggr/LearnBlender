import * as THREE from "three";
import { blendShapes, cageFaces, drawnFaces, edgeLines, edgeSides, faceNormal, modifierFaces, movedEdges, placeOf, seamEdges, selectionAt, shapePositions, silhouette, surface, surfaceFaces, triangles, type Build, type EdgeSides, type Positions, type Surface } from "../../lib/build";
import { marksParts, objectOutlines, objectSides, picksObjects } from "../../lib/objects";
import { alike, facePaints, mixNumbers, paintNumbers, placeIn, uvAt, type Paint } from "../../lib/paint";
import type { Mode, SelectMode } from "@/lib/frames";
import { jointsOf, selectedParts, type Joints } from "../../lib/selection";
import {
  COLOR,
  EDGE_WIDTH,
  endPoints,
  faceMaterial,
  GHOST_DASH,
  lineSegments,
  objectOutline,
  ORDER,
  OUTLINE_WIDTH,
  PAINT_PARTS,
  pictureTexture,
  pointAt,
  pointMaterial,
  SEAM_WIDTH,
  SELECTED_EDGE_WIDTH,
  SELECTED_POINT_GROWTH,
  setAttributes,
  setLines,
} from "./drawing";
import { pickedEdgeLines, pickedWidth, setPickedEdges } from "./pickedEdges";

export interface Look {
  /** a shape of the build */
  model: string;
  mode: Mode;
  /** what a click selects in Edit Mode; without one there are dots and selected faces */
  selectMode?: SelectMode;
  /** groups that are selected. In Object Mode of a build that names its objects: the selected objects */
  select: string[];
  /** the selected object that is the active one, as in `Frame` */
  active?: string;
  /** the select modes the selection has been through, as in `Frame` */
  passed?: SelectMode[];
  /** new parts are selected all at once, as in `Frame` */
  together?: true;
  /** the orange line round a selected object: round the whole model, or round each selected object of a build that names them */
  outline: boolean;
  /**
   * Groups of faces to show in orange on the solid look, in place of `select`. In a build that names its objects they
   * are lighter instead, and `select` keeps its lines: there orange is for the selected objects.
   */
  highlight?: string[];
}

const NO_FACES: Set<number> = new Set();

/** A shape's paints and where its vertices are, which is where a pattern lies on it. */
interface Coat {
  paints: (Paint | null)[];
  positions: Positions;
}

/**
 * The paints of two shapes for each corner of the drawn faces, as the shader of `faceMaterial` takes them, and how far
 * the shader has to go from the first to the second. `faces` and `vertices` say which face and vertex a corner is of.
 *
 * Where the two paints of a face are alike, both sides get the paint part way between them. Then a stop moves and
 * a pattern grows, as in Blender, and nothing fades. When that is so for every face, the shader has nothing to blend.
 */
function paintAttributes(build: Build, faces: number[], vertices: number[], from: Coat, to: Coat, mix: number) {
  const pictures = Object.keys(build.images ?? {});
  const sides = [from, to].map(({ paints }) => paints.map((paint) => paintNumbers(paint, pictures.indexOf(paint?.image ?? ""))));
  const glides = from.paints.map((paint, face) => alike(paint, to.paints[face]));
  const attributes: Record<string, { values: number[]; size: number }> = {};
  let same = true;
  const filled = sides.map((numbers, side) => {
    const { paints, positions } = side === 0 ? from : to;
    return faces.map((face, corner) => {
      const [paint, vertex] = [paints[face], vertices[corner]];
      return [...numbers[face], ...(paint?.image !== undefined ? uvAt(build, paint, face, vertex) : placeIn(paint, ...(pointAt(positions, vertex) as [number, number, number])))];
    });
  });
  faces.forEach((face, corner) => {
    if (glides[face]) filled[0][corner] = filled[1][corner] = mixNumbers(filled[0][corner], filled[1][corner], mix);
    else same = false;
  });
  filled.forEach((corners, side) => {
    let at = 0;
    for (const [name, size] of PAINT_PARTS) {
      const start = at;
      attributes[name + "AB"[side]] = { values: corners.flatMap((numbers) => numbers.slice(start, start + size)), size };
      at += size;
    }
  });
  return { attributes, blend: same ? 0 : mix };
}

/** A direction of length 1. One without a length stays without. */
const unit = (direction: number[]) => {
  const length = Math.hypot(...direction) || 1;
  return direction.map((value) => value / length);
};

/**
 * For each vertex of a shape, the mean of the normals of the faces that meet at its place, of length 1. A larger face
 * counts for more, as its normal is longer. A folded strip has vertices of its own on both of its sides, in one place:
 * they get one normal, or there would be a crease. A vertex that only folded faces have is where no face is drawn: 0.
 */
function smoothNormals(build: Build, shape: string): number[][] {
  const at = shapePositions(build, shape);
  const places = Array.from({ length: at.length / 3 }, (_, vertex) => placeOf(at, vertex));
  const cage = cageFaces(build, shape);
  const sums = new Map<string, number[]>();
  for (const face of drawnFaces(build, at)) {
    if (cage.has(face)) continue;
    const normal = faceNormal(build.faces[face], at);
    for (const place of new Set(build.faces[face].map((vertex) => places[vertex]))) {
      const sum = sums.get(place) ?? sums.set(place, [0, 0, 0]).get(place)!;
      normal.forEach((value, axis) => (sum[axis] += value));
    }
  }
  return places.map((place) => unit(sums.get(place) ?? [0, 0, 0]));
}

/** How strong the dashes of the goal are. */
const GHOST_OPACITY = 0.4;

/** The lesson's mesh in one look, or part way between two. In Blender coordinates. It does not draw itself. */
export function createModel(pixelRatio: number) {
  /** The parts of the model. Which of them show depends on the look. */
  const faces = new THREE.Mesh(new THREE.BufferGeometry(), faceMaterial());
  faces.renderOrder = ORDER.faces;
  const points = new THREE.Points(new THREE.BufferGeometry(), pointMaterial(pixelRatio));
  points.renderOrder = ORDER.points;
  const edges = lineSegments(COLOR.edge, EDGE_WIDTH, ORDER.edges);
  // The dark edges are in the same place, so these are moved forward a little.
  const selectedEdges = lineSegments(COLOR.select, SELECTED_EDGE_WIDTH, ORDER.selectedEdges, {
    polygonOffset: true,
    polygonOffsetFactor: -1,
    polygonOffsetUnits: -2,
  });
  const pickedEdges = pickedEdgeLines();
  const seams = lineSegments(COLOR.seam, SEAM_WIDTH, ORDER.seams);
  const outline = lineSegments(COLOR.select, OUTLINE_WIDTH * 2, ORDER.outline, { depthTest: false, depthWrite: false });
  const ghost = lineSegments(COLOR.ghost, 1, ORDER.ghost, {
    transparent: true,
    opacity: GHOST_OPACITY,
    depthWrite: false,
    dashed: true,
    dashSize: GHOST_DASH[0],
    gapSize: GHOST_DASH[1],
  });
  // The lines of a part that a modifier makes. Edit Mode has none on it, so they go and come with the mode.
  const leavingEdges = lineSegments(COLOR.edge, EDGE_WIDTH, ORDER.edges);
  const arrivingEdges = lineSegments(COLOR.edge, EDGE_WIDTH, ORDER.edges);
  const group = new THREE.Group();
  group.visible = false;
  group.add(faces, points, edges, selectedEdges, pickedEdges, outline, ghost, leavingEdges, arrivingEdges, seams);

  let build: Build | null = null;
  let shown: { look: Look; to?: Look; mix: number } | null = null;
  let ghostShape: string | null = null;
  /** the shown positions, and what is drawn of them */
  let positions: Float32Array = new Float32Array();
  let skin: Surface = { faces: [], sides: [], corners: [] };
  /** `skin` without the faces that are plain all the way: what Edit Mode has lines, points and a selection on */
  let mesh: Surface = skin;
  /** the faces of `skin` that are filled: all but a cage, which is only lines. And their edges, for the outline */
  let solid: number[] = [];
  let rim: EdgeSides[] = [];
  let joints: Joints = { cornerOf: [], ends: [], around: new Map() };
  /** the shape or the blend that `skin` and `mesh` belong to: a blend draws the same faces and edges all the way */
  let skinKey = "";
  /** the shape and the ghost that the dashes belong to */
  let ghostKey = "";
  /** how much of the outline shows, 0 to 1 */
  let outlined = 0;
  /** the edges in the outline now, to notice when it changes */
  let outlineKey = "";
  /** The outline of each object, in a build that names its objects. `amount`, `sides` and `key` are as above, for one object. */
  let rings: (ReturnType<typeof objectOutline> & { name: string; sides: EdgeSides[]; amount: number; key: string })[] = [];
  const [activeColor, selectedColor] = [new THREE.Color(COLOR.select), new THREE.Color(COLOR.selectedObject)];
  /** the paint of every face, by shape, in a build that has paints */
  const coats = new Map<string, (Paint | null)[]>();
  const coatsOf = (shape: string) => coats.get(shape) ?? coats.set(shape, facePaints(build!, shape)).get(shape)!;

  /** the normals of `smoothNormals`, by shape */
  const rounds = new Map<string, number[][]>();
  const roundsOf = (shape: string) => rounds.get(shape) ?? rounds.set(shape, smoothNormals(build!, shape)).get(shape)!;

  /** The dashes only depend on the shape a blend starts from, so they stay the same while it plays. */
  const updateGhost = () => {
    if (!build || !shown) return;
    const { look, to, mix } = shown;
    const from = to && mix >= 1 ? to.model : look.model;
    const key = `${from}>${ghostShape}`;
    if (key === ghostKey) return;
    ghostKey = key;
    if (ghostShape === null) return setLines(ghost, []);
    const goal = shapePositions(build, ghostShape);
    setLines(ghost, endPoints(movedEdges(build, shapePositions(build, from), goal, surfaceFaces(build, ghostShape), surfaceFaces(build, from)), goal));
  };

  /** A cage shows only in Edit Mode, so the dashes of a goal that has one do too. */
  const fadeGhost = () => {
    if (!build || !shown) return;
    const { look, to = look, mix } = shown;
    const caged = ghostShape !== null && cageFaces(build, ghostShape).size > 0;
    const inEdit = THREE.MathUtils.lerp(look.mode === "edit" ? 1 : 0, to.mode === "edit" ? 1 : 0, mix);
    ghost.material.opacity = GHOST_OPACITY * (caged ? inEdit : 1);
  };

  /** Works out the picture again from the state above. */
  const rebuild = () => {
    group.visible = build !== null && shown !== null;
    if (!build || !shown) return;
    fadeGhost();
    const { look, to = look, mix } = shown;
    const [start, end] = [shapePositions(build, look.model), shapePositions(build, to.model)];
    positions = blendShapes(build, look.model, to.model, mix);
    const blending = look.model !== to.model && mix > 0 && mix < 1;
    const isEditing = (style: Look) => (style.mode === "edit" && !style.highlight ? 1 : 0);
    const editing = THREE.MathUtils.lerp(isEditing(look), isEditing(to), mix);
    // What a modifier makes is plain in Edit Mode: shaded, and nothing else. At an end of the way only that look counts.
    const ends = [mix < 1 ? look : to, mix > 0 ? to : look];
    // A cage is not filled. On the way between two looks that goes for both, so that it never hides the surface inside it.
    const cages = ends.map((style) => cageFaces(build!, style.model));
    const hollow = cages[0].size + cages[1].size > 0 ? new Set([...cages[0], ...cages[1]]) : NO_FACES;
    // Object Mode has no lines on a cage, nor on the surface a modifier makes of it.
    const [plainFrom, plainTo] = ends.map((style, end) =>
      style.mode === "edit" ? modifierFaces(build!, style.model) : cages[end].size > 0 ? new Set([...cages[end], ...modifierFaces(build!, style.model)]) : NO_FACES,
    );
    // Points and a selection are only in Edit Mode, so a look in Object Mode has no say in where they are.
    const [sayFrom, sayTo] = ends.map((style) => style.mode === "edit");
    const plain = !sayFrom ? plainTo : !sayTo ? plainFrom : new Set([...plainFrom].filter((face) => plainTo.has(face)));
    const key = `${blending ? `${look.model}>${to.model}` : mix < 1 ? look.model : to.model} ${[...plain]} ${[...hollow]}`;
    if (key !== skinKey) {
      skinKey = key;
      const at = blending ? blendShapes(build, look.model, to.model, 0.5) : positions;
      skin = surface(build, at);
      mesh = plain.size > 0 ? surface(build, at, plain) : skin;
      joints = jointsOf(build, at, mesh);
      solid = hollow.size > 0 ? skin.faces.filter((face) => !hollow.has(face)) : skin.faces;
      rim = hollow.size > 0 ? edgeSides(build, at, solid) : skin.sides;
      for (const ring of rings) ring.sides = objectSides(build, skin.sides, ring.name);
    }

    const hasSelectMode = !look.highlight && !to.highlight && (look.selectMode ?? to.selectMode) !== undefined;
    // Where `select` names objects, no part of the mesh is selected.
    const [inMesh, toInMesh] = [look, to].map((style) => (picksObjects(build!, style) ? { ...style, select: [] } : style));
    const parts = hasSelectMode ? selectedParts(build, mesh, joints, inMesh, toInMesh, mix) : null;
    const selection = parts
      ? new Map(mesh.faces.map((face, i) => [face, parts.faces[i]]))
      : selectionAt(build, look.highlight ?? inMesh.select, to.highlight ?? toInMesh.select, mix);
    const amountOf = (face: number) => selection.get(face) ?? 0;
    const mostOf = (of: number[]) => Math.max(...of.map(amountOf));

    const split = triangles(build, solid);
    const normals = new Map(solid.map((face) => [face, faceNormal(build!.faces[face], positions)]));
    const perCorner = split.face.flatMap((face) => [face, face, face]);
    // Shade Smooth: each corner gets the mean of the faces that meet there, so the light blends across them. On the way
    // between two shapes it goes from the one to the other: worked out on the way, a strip that opens would jump.
    const smooth = THREE.MathUtils.lerp(...(ends.map((style) => (build!.smooth?.includes(style.model) ? 1 : 0)) as [number, number]), mix);
    const [roundFrom, roundTo] = smooth > 0 ? ends.map((style) => roundsOf(style.model)) : [];
    const normalAt = (face: number, corner: number) => {
      const flat = normals.get(face)!;
      if (!roundFrom) return flat;
      const [before, after] = [roundFrom, roundTo].map((round) => round[split.index[corner]]);
      const mean = unit(before.map((value, axis) => value * (1 - mix) + after[axis] * mix));
      return unit(flat).map((value, axis) => value * (1 - smooth) + mean[axis] * smooth);
    };
    // Each face has the paint of both shapes. A pattern lies on a shape as that shape is, not as the blend is.
    const coat = build.paints && paintAttributes(build, perCorner, split.index, { paints: coatsOf(look.model), positions: start }, { paints: coatsOf(to.model), positions: end }, mix);
    setAttributes(faces, {
      position: { values: split.index.flatMap((vertex) => pointAt(positions, vertex)), size: 3 },
      normal: { values: perCorner.flatMap(normalAt), size: 3 },
      selected: { values: perCorner.map(amountOf), size: 1 },
      ...coat?.attributes,
    });
    faces.material.uniforms.blend.value = coat?.blend ?? 0;
    faces.material.uniforms.mark.value = marksParts(build) && (look.highlight ?? to.highlight) ? 1 : 0;

    const lines = edgeLines(skin.sides, plainFrom, plainTo);
    setLines(edges, endPoints(lines.steady, positions));
    setLines(leavingEdges, endPoints(lines.leaving, positions));
    leavingEdges.material.linewidth = EDGE_WIDTH * (1 - mix);
    setLines(arrivingEdges, endPoints(lines.arriving, positions));
    arrivingEdges.material.linewidth = EDGE_WIDTH * mix;
    const selectedSides = mesh.sides.filter((side) => !parts && editing > 0 && mostOf(side.faces) >= 0.5);
    setLines(selectedEdges, endPoints(selectedSides.map(({ edge }) => edge), positions));
    const pickedAt = THREE.MathUtils.lerp(pickedWidth(look.selectMode), pickedWidth(to.selectMode), mix);
    setPickedEdges(pickedEdges, mesh.sides, parts?.ends ?? mesh.sides.map(() => [0, 0]), positions, pickedAt);

    // An edge is a seam or it is not, so the red comes and goes at once, half way.
    const nearest = mix < 0.5 ? look : to;
    setLines(seams, isEditing(nearest) ? endPoints(seamEdges(build, nearest.model), positions) : []);

    const dots = parts ? parts.dots : editing;
    points.visible = dots > 0;
    points.material.uniforms.opacity.value = dots;
    points.material.uniforms.growth.value = parts ? SELECTED_POINT_GROWTH : 0;
    setAttributes(points, {
      position: { values: mesh.corners.flatMap(({ vertex }) => pointAt(positions, vertex)), size: 3 },
      selected: { values: parts ? parts.corners : mesh.corners.map((corner) => mostOf(corner.faces)), size: 1 },
    });

    const [ringed, toRinged] = [look, to].map((style) => (style.outline ? style : { ...style, select: [] }));
    objectOutlines(build, ringed, toRinged, mix).forEach(({ amount, active }, i) => {
      const ring = rings[i];
      ring.amount = amount;
      ring.key = "";
      ring.mask.visible = amount > 0;
      const own = new Set(build!.groups[ring.name]);
      const corners = split.index.filter((_, corner) => own.has(perCorner[corner]));
      setAttributes(ring.mask, { position: { values: corners.flatMap((vertex) => pointAt(positions, vertex)), size: 3 } });
      for (const line of [ring.line, ring.behind]) {
        line.visible = false;
        line.material.linewidth = OUTLINE_WIDTH * 2 * amount; // only the outer half is drawn
        line.material.color.lerpColors(selectedColor, activeColor, active);
      }
    });
    // With objects, the line is round the selected ones and never round the whole model.
    outlined = build.objects ? 0 : THREE.MathUtils.lerp(look.outline ? 1 : 0, to.outline ? 1 : 0, mix);
    outline.material.linewidth = OUTLINE_WIDTH * 2 * outlined; // the solid faces cover its inner half
    outline.visible = false;
    outlineKey = "";
    updateGhost();
  };

  return {
    group,
    /** the solid faces, to find what is under the pointer */
    faces,
    setBuild(next: Build | null) {
      const painted = Boolean(next?.paints);
      // The pictures belong to one build, so a build with any gets a material of its own.
      if (painted !== "PAINTED" in faces.material.defines || next?.images || "PICTURES" in faces.material.defines) {
        faces.material.dispose();
        faces.material = faceMaterial(painted, pictureTexture(next?.images));
      }
      coats.clear();
      rounds.clear();
      build = next;
      for (const { mask, line, behind } of rings) {
        group.remove(mask, line, behind);
        for (const part of [mask, line]) part.geometry.dispose(); // `behind` has the geometry of `line`
        for (const part of [mask, line, behind]) part.material.dispose();
      }
      rings = (next?.objects ?? []).map((name, i) => ({ ...objectOutline(i), name, sides: [], amount: 0, key: "" }));
      for (const { mask, line, behind } of rings) group.add(mask, line, behind);
      shown = null; // it may name shapes the new build does not have
      ghostShape = null;
      skinKey = "";
      ghostKey = "";
      rebuild();
    },
    /** See `Stage.show`. */
    show(look: Look, to?: Look, mix = 0) {
      shown = { look, to, mix };
      rebuild();
    },
    setGhost(shape: string | null) {
      ghostShape = shape;
      updateGhost();
      fadeGhost();
    },
    /** The outline depends on where the camera is, so it is found again before each drawing. */
    updateOutline(camera: THREE.Camera) {
      if (!build || !shown) return;
      const eye = group.worldToLocal(camera.position.clone());
      for (const ring of rings) {
        if (ring.amount === 0) continue;
        const rim = silhouette(build, positions, ring.sides, [eye.x, eye.y, eye.z]);
        if (rim.join("|") === ring.key) continue;
        ring.key = rim.join("|");
        setLines(ring.line, endPoints(rim, positions));
        ring.behind.geometry = ring.line.geometry;
        ring.behind.visible = ring.line.visible;
      }
      if (outlined === 0) return;
      const found = silhouette(build, positions, rim, [eye.x, eye.y, eye.z]);
      const key = found.join("|");
      if (key === outlineKey) return;
      outlineKey = key;
      setLines(outline, endPoints(found, positions));
    },
  };
}
