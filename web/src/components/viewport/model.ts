import * as THREE from "three";
import { blendShapes, cageFaces, drawnFaces, edgeLines, edgeSides, faceNormal, groupFaces, linelessFaces, modifierFaces, movedEdges, passesThrough, placeOf, seamEdges, selectionAt, shapePositions, silhouette, surface, surfaceFaces, wireFaces, triangles, type Build, type EdgeSides, type Positions, type Surface } from "../../lib/build";
import { editedFaces, marksParts, objectFaces, objectOutlines, objectSides, picksObjects } from "../../lib/objects";
import { alike, facePaints, hasPatterns, mixNumbers, paintNumbers, placeIn, uvAt, type Paint } from "../../lib/paint";
import type { Mode, SelectMode } from "@/lib/frames";
import { BONE_MODES, isBlue } from "../../lib/rig";
import { jointsOf, selectedParts, type Joints } from "../../lib/selection";
import {
  COLOR,
  EDGE_WIDTH,
  emptyGeometry,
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
  /** the orange line around a selected object: around the whole model, or around each selected object of a build that names them */
  outline: boolean;
  /**
   * Groups of faces to show in orange on the solid look, in place of `select`. In a build that names its objects they
   * are lighter instead, and `select` keeps its lines: there orange is for the selected objects.
   */
  highlight?: string[];
  /** groups of faces that show their back in red, as in `Frame` */
  inwards?: string[];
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
  // Most faces share a paint, and a sculpt has thousands of faces.
  const known = new Map<Paint | null, number[]>();
  const numbersOf = (paint: Paint | null) =>
    known.get(paint) ?? known.set(paint, paintNumbers(paint, pictures.indexOf(paint?.image ?? ""), pictures.indexOf(paint?.normals ?? ""))).get(paint)!;
  const placeOn = ({ paints, positions }: Coat, face: number, vertex: number) => {
    const paint = paints[face];
    if (paint?.uv !== undefined) return uvAt(build, paint, face, vertex);
    return placeIn(paint, positions[vertex * 3], positions[vertex * 3 + 1], positions[vertex * 3 + 2]);
  };
  const attributes: Record<string, { values: Float32Array; size: number }> = {};
  const parts = ["A", "B"].map((side) => PAINT_PARTS.map(([name, size]) => (attributes[name + side] = { values: new Float32Array(faces.length * size), size })));
  const fill = (side: number, corner: number, numbers: number[], place: number[]) => {
    let at = 0;
    for (const { values, size } of parts[side]) {
      for (let i = 0; i < size; i++, at++) values[corner * size + i] = at < numbers.length ? numbers[at] : place[at - numbers.length];
    }
  };
  let same = true;
  let last = -1; // the corners of a face follow each other
  let [before, after] = [[] as number[], [] as number[]];
  let glides = true;
  faces.forEach((face, corner) => {
    const vertex = vertices[corner];
    if (face !== last) {
      last = face;
      [before, after] = [numbersOf(from.paints[face]), numbersOf(to.paints[face])];
      glides = alike(from.paints[face], to.paints[face]);
      if (glides && before !== after) before = after = mixNumbers(before, after, mix);
      if (!glides) same = false;
    }
    let [start, end]: number[][] = [placeOn(from, face, vertex), placeOn(to, face, vertex)];
    if (glides) start = end = mixNumbers(start, end, mix);
    fill(0, corner, before, start);
    fill(1, corner, after, end);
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

/** What is drawn of the bones comes after all of the body, in this small part of the depth in front of it. */
const BONE_ORDER = 10;
const BONE_DEPTH = 0.05;
/** The outlines of bones and of the body use the same stencil, so they count from different numbers. */
const BONE_STENCIL = 200;

/** Draws an object in front of everything else, as In Front does in Blender. Among each other such objects keep their depth. */
function putInFront(object: THREE.Object3D) {
  object.renderOrder += BONE_ORDER;
  const before = object.onBeforeRender;
  object.onBeforeRender = function (this: THREE.Object3D, renderer, ...rest) {
    before.call(this, renderer, ...rest);
    (renderer.getContext() as WebGL2RenderingContext).depthRange(0, BONE_DEPTH);
  };
  object.onAfterRender = (renderer) => (renderer.getContext() as WebGL2RenderingContext).depthRange(0, 1);
}

/**
 * The lesson's mesh in one look, or part way between two. In Blender coordinates. It does not draw itself.
 * With `bones` it is the rig of a build, see lib/rig.ts: in front of the body, and selected in every mode of bones.
 */
export function createModel(pixelRatio: number, bones = false) {
  /** The parts of the model. Which of them show depends on the look. */
  const faces = new THREE.Mesh(emptyGeometry("position", "normal"), faceMaterial());
  faces.renderOrder = ORDER.faces;
  const points = new THREE.Points(emptyGeometry("position"), pointMaterial(pixelRatio));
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
  if (bones) for (const part of group.children) putInFront(part);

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
  const [pickColor, poseColor] = [new THREE.Color(COLOR.select), new THREE.Color(COLOR.pose)];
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
    const now = shapePositions(build, from);
    let without = surfaceFaces(build, ghostShape);
    // Of bones, only those that are still to be made. The dashes of one that is only turned would hang in the air.
    if (bones) without = new Set([...without, ...drawnFaces(build, now)]);
    setLines(ghost, endPoints(movedEdges(build, now, goal, without, surfaceFaces(build, from)), goal));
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
    const isEditing = (style: Look) => ((bones ? BONE_MODES.includes(style.mode) : style.mode === "edit") && !style.highlight ? 1 : 0);
    // A crate that folds open shows the inside of its sides. Everywhere else only the front of a face is drawn.
    faces.material.side = blending && !build.rig && passesThrough(build, look.model, to.model) ? THREE.DoubleSide : THREE.FrontSide;
    const editing = THREE.MathUtils.lerp(isEditing(look), isEditing(to), mix);
    // What a modifier makes is plain in Edit Mode: shaded, and nothing else. At an end of the way only that look counts.
    const ends = [mix < 1 ? look : to, mix > 0 ? to : look];
    // A cage is not filled. On the way between two looks that goes for both, so that it never hides the surface inside it.
    const cages = ends.map((style) => cageFaces(build!, style.model));
    // Neither is an object with Display As on Wire, which keeps its lines in every mode.
    const unfilled = [...cages, ...ends.map((style) => wireFaces(build!, style.model))];
    const hollow = unfilled.some((faces) => faces.size > 0) ? new Set(unfilled.flatMap((faces) => [...faces])) : NO_FACES;
    // The other modes have no lines on a cage, nor on the surface a modifier makes of it, nor on clay or under a large picture.
    const [plainFrom, plainTo] = ends.map((style, end) => {
      if (style.mode === "edit" && !bones) {
        const made = new Set(modifierFaces(build!, style.model));
        // Blender draws lines and points only on the object that is edited.
        const edited = editedFaces(build!, style);
        if (edited) {
          const own = new Set(edited);
          build!.faces.forEach((_, face) => own.has(face) || made.add(face));
        }
        return build!.clayGroups ? new Set([...made, ...groupFaces(build!, build!.clayGroups)]) : made;
      }
      return cages[end].size > 0 ? new Set([...cages[end], ...modifierFaces(build!, style.model)]) : linelessFaces(build!, style.model);
    });
    // Points and a selection are only in Edit Mode, so a look in Object Mode has no say in where they are.
    const [sayFrom, sayTo] = ends.map((style) => !bones && style.mode === "edit");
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
    const inward = selectionAt(build, look.inwards ?? [], to.inwards ?? [], mix);
    const amountOf = (face: number) => selection.get(face) ?? 0;
    const mostOf = (of: number[]) => Math.max(...of.map(amountOf));

    // Shade Smooth: each corner gets the mean of the faces that meet there, so the light blends across them. On the way
    // between two shapes it goes from the one to the other: worked out on the way, a strip that opens would jump.
    const smooth = THREE.MathUtils.lerp(...(ends.map((style) => (build!.smooth?.includes(style.model) ? 1 : 0)) as [number, number]), mix);
    const [roundFrom, roundTo] = smooth > 0 ? ends.map((style) => roundsOf(style.model)) : [];
    const split = triangles(build, solid, positions);
    const normals = new Map(solid.map((face) => {
      const normal = faceNormal(build!.faces[face], positions);
      return [face, smooth > 0 ? unit(normal) : normal];
    }));
    const perCorner = split.face.flatMap((face) => [face, face, face]);
    // The normal of each vertex part way. Worked out once: a vertex of a sculpt has six corners.
    const means = roundFrom?.map((before, vertex) => unit(before.map((value, axis) => value * (1 - mix) + roundTo[vertex][axis] * mix)));
    const facing = new Float32Array(perCorner.length * 3);
    const places = new Float32Array(perCorner.length * 3);
    perCorner.forEach((face, corner) => {
      const vertex = split.index[corner];
      const flat = normals.get(face)!;
      for (let axis = 0; axis < 3; axis++) {
        facing[corner * 3 + axis] = means ? flat[axis] * (1 - smooth) + means[vertex][axis] * smooth : flat[axis];
        places[corner * 3 + axis] = positions[vertex * 3 + axis];
      }
    });
    // Each face has the paint of both shapes. A pattern lies on a shape as that shape is, not as the blend is.
    const coat = build.paints && paintAttributes(build, perCorner, split.index, { paints: coatsOf(look.model), positions: start }, { paints: coatsOf(to.model), positions: end }, mix);
    // On the way into or out of Weight Paint there is one list of weights, and its colors come and go.
    const listed = [look, to].map((style) => (style.mode === "weight" ? build!.weights?.[style.model] : undefined));
    const [weightFrom, weightTo] = [listed[0] ?? listed[1], listed[1] ?? listed[0]];
    faces.material.uniforms.weighted.value = THREE.MathUtils.lerp(listed[0] ? 1 : 0, listed[1] ? 1 : 0, mix);
    const blue = THREE.MathUtils.lerp(...([look, to].map((style) => (isBlue(style.mode) ? 1 : 0)) as [number, number]), mix);
    selectedEdges.material.color.lerpColors(pickColor, poseColor, bones ? blue : 0);
    faces.material.uniforms.pick.value.copy(selectedEdges.material.color).convertLinearToSRGB();
    setAttributes(faces, {
      position: { values: places, size: 3 },
      normal: { values: facing, size: 3 },
      selected: { values: perCorner.map(amountOf), size: 1 },
      inward: { values: perCorner.map((face) => inward.get(face) ?? 0), size: 1 },
      ...(build.weights && { weight: { values: split.index.map((vertex) => THREE.MathUtils.lerp(weightFrom?.[vertex] ?? 0, weightTo?.[vertex] ?? 0, mix)), size: 1 } }),
      ...coat?.attributes,
    });
    faces.material.uniforms.blend.value = coat?.blend ?? 0;
    faces.material.uniforms.mark.value = marksParts(build) && (look.highlight ?? to.highlight) ? 1 : 0;

    // Blender draws the points and handles of a curve over everything. In Edit Mode only the edited object has lines.
    const inFront = build.cageInFront === true && ends.every((style) => style.mode === "edit" && cageFaces(build!, style.model).size > 0);
    for (const { material } of [edges, leavingEdges, arrivingEdges, pickedEdges, points]) material.depthTest = !inFront;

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
    setLines(seams, isEditing(nearest) ? endPoints(seamEdges(build, nearest.model, editedFaces(build, nearest)), positions) : []);

    const dots = bones ? 0 : parts ? parts.dots : editing;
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
      const own = new Set(objectFaces(build!, ring.name));
      const corners = split.index.filter((_, corner) => own.has(perCorner[corner]));
      setAttributes(ring.mask, { position: { values: corners.flatMap((vertex) => pointAt(positions, vertex)), size: 3 } });
      for (const line of [ring.line, ring.behind]) {
        line.visible = false;
        line.material.linewidth = OUTLINE_WIDTH * 2 * amount; // only the outer half is drawn
        line.material.color.lerpColors(selectedColor, activeColor, active);
      }
    });
    // With objects, the line is around the selected ones and never around the whole model.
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
      const patterns = hasPatterns(next);
      if (painted !== "PAINTED" in faces.material.defines || patterns !== "PATTERNS" in faces.material.defines || next?.images || "PICTURES" in faces.material.defines) {
        faces.material.dispose();
        faces.material = faceMaterial(painted, pictureTexture(next?.images), patterns);
      }
      coats.clear();
      rounds.clear();
      build = next;
      for (const { mask, line, behind } of rings) {
        group.remove(mask, line, behind);
        for (const part of [mask, line]) part.geometry.dispose(); // `behind` has the geometry of `line`
        for (const part of [mask, line, behind]) part.material.dispose();
      }
      rings = (next?.objects ?? []).map((name, i) => ({ ...objectOutline(i, bones ? BONE_STENCIL : 0), name, sides: [], amount: 0, key: "" }));
      for (const { mask, line, behind } of rings) {
        group.add(mask, line, behind);
        if (bones) for (const part of [mask, line, behind]) putInFront(part);
      }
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
