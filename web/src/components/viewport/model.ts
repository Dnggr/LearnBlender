import * as THREE from "three";
import { changedAreas, faceNormal, mixPositions, movedEdges, partPoint, selectionAt, shapePositions, silhouette, surface, triangles, type Build, type Surface } from "../../lib/build";
import type { Mode, SelectMode } from "@/lib/frames";
import type { Vec3 } from "@/lib/hotspots";
import { jointsOf, selectedParts, type Joints } from "../../lib/selection";
import {
  COLOR,
  EDGE_WIDTH,
  endPoints,
  faceMaterial,
  GHOST_DASH,
  lineSegments,
  ORDER,
  OUTLINE_WIDTH,
  pointAt,
  pointMaterial,
  SELECTED_EDGE_WIDTH,
  SELECTED_POINT_GROWTH,
  setAttributes,
  setLines,
  WIRE_OPACITY,
} from "./drawing";
import { pickedEdgeLines, pickedWidth, setPickedEdges } from "./pickedEdges";

export interface Look {
  /** a shape of the build */
  model: string;
  mode: Mode;
  /** what a click selects in Edit Mode; without one there are dots and selected faces */
  selectMode?: SelectMode;
  /** groups that are selected */
  select: string[];
  /** the select modes the selection has been through, as in `Frame` */
  passed?: SelectMode[];
  /** new parts are selected all at once, as in `Frame` */
  together?: true;
  /** the orange line round a selected object */
  outline: boolean;
  /** groups of faces to show in orange on the solid look, in place of `select` */
  highlight?: string[];
}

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
  const outline = lineSegments(COLOR.select, OUTLINE_WIDTH * 2, ORDER.outline, { depthTest: false, depthWrite: false });
  const ghost = lineSegments(COLOR.ghost, 1, ORDER.ghost, {
    transparent: true,
    opacity: 0.4,
    depthWrite: false,
    dashed: true,
    dashSize: GHOST_DASH[0],
    gapSize: GHOST_DASH[1],
  });
  const group = new THREE.Group();
  group.visible = false;
  group.add(faces, points, edges, selectedEdges, pickedEdges, outline, ghost);

  let build: Build | null = null;
  let shown: { look: Look; to?: Look; mix: number } | null = null;
  let ghostShape: string | null = null;
  let wire = false;
  /** the shown positions, and what is drawn of them */
  let positions: Float32Array = new Float32Array();
  let skin: Surface = { faces: [], sides: [], corners: [] };
  let joints: Joints = { cornerOf: [], ends: [], around: new Map() };
  /** the shape or the blend that `skin` belongs to: a blend draws the same faces and edges all the way */
  let skinKey = "";
  /** the shape and the ghost that the dashes belong to */
  let ghostKey = "";
  /** how much of the outline shows, 0 to 1 */
  let outlined = 0;
  /** what changes between the two looks, and what that belongs to */
  let changed: { key: string; areas: number[][] } = { key: "", areas: [] };
  /** the edges in the outline now, to notice when it changes */
  let outlineKey = "";

  const setOutlineWidth = () => {
    // Without solid faces over it, the outline shows at its whole width.
    outline.material.linewidth = OUTLINE_WIDTH * (wire ? 1 : 2) * outlined;
  };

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
    setLines(ghost, endPoints(movedEdges(build, shapePositions(build, from), goal), goal));
  };

  /** Works out the picture again from the state above. */
  const rebuild = () => {
    group.visible = build !== null && shown !== null;
    if (!build || !shown) return;
    const { look, to = look, mix } = shown;
    const [start, end] = [shapePositions(build, look.model), shapePositions(build, to.model)];
    positions = mixPositions(start, end, mix, start.slice());
    const blending = look.model !== to.model && mix > 0 && mix < 1;
    const key = blending ? `${look.model}>${to.model}` : mix < 1 ? look.model : to.model;
    if (key !== skinKey) {
      skinKey = key;
      const at = blending ? mixPositions(start, end, 0.5, start.slice()) : positions;
      skin = surface(build, at);
      joints = jointsOf(build, at, skin);
    }

    const isEditing = (style: Look) => (style.mode === "edit" && !style.highlight ? 1 : 0);
    const editing = THREE.MathUtils.lerp(isEditing(look), isEditing(to), mix);
    const hasSelectMode = !look.highlight && !to.highlight && (look.selectMode ?? to.selectMode) !== undefined;
    const parts = hasSelectMode ? selectedParts(build, skin, joints, look, to, mix) : null;
    const selection = parts
      ? new Map(skin.faces.map((face, i) => [face, parts.faces[i]]))
      : selectionAt(build, look.highlight ?? look.select, to.highlight ?? to.select, mix);
    const amountOf = (face: number) => selection.get(face) ?? 0;
    const mostOf = (of: number[]) => Math.max(...of.map(amountOf));

    const split = triangles(build, skin.faces);
    const normals = new Map(skin.faces.map((face) => [face, faceNormal(build!.faces[face], positions)]));
    const perCorner = split.face.flatMap((face) => [face, face, face]);
    setAttributes(faces, {
      position: { values: split.index.flatMap((vertex) => pointAt(positions, vertex)), size: 3 },
      normal: { values: perCorner.flatMap((face) => normals.get(face)!), size: 3 },
      selected: { values: perCorner.map(amountOf), size: 1 },
    });

    setLines(edges, endPoints(skin.sides.map(({ edge }) => edge), positions));
    const selectedSides = skin.sides.filter((side) => !parts && editing > 0 && mostOf(side.faces) >= 0.5);
    setLines(selectedEdges, endPoints(selectedSides.map(({ edge }) => edge), positions));
    const pickedAt = THREE.MathUtils.lerp(pickedWidth(look.selectMode), pickedWidth(to.selectMode), mix);
    setPickedEdges(pickedEdges, skin.sides, parts?.ends ?? skin.sides.map(() => [0, 0]), positions, pickedAt);

    const dots = parts ? parts.dots : editing;
    points.visible = dots > 0;
    points.material.uniforms.opacity.value = dots;
    points.material.uniforms.growth.value = parts ? SELECTED_POINT_GROWTH : 0;
    setAttributes(points, {
      position: { values: skin.corners.flatMap(({ vertex }) => pointAt(positions, vertex)), size: 3 },
      selected: { values: parts ? parts.corners : skin.corners.map((corner) => mostOf(corner.faces)), size: 1 },
    });

    outlined = THREE.MathUtils.lerp(look.outline ? 1 : 0, to.outline ? 1 : 0, mix);
    setOutlineWidth();
    outline.visible = false;
    outlineKey = "";
    updateGhost();
  };

  return {
    group,
    /** the solid faces, to find what is under the pointer */
    faces,
    setBuild(next: Build | null) {
      build = next;
      shown = null; // it may name shapes the new build does not have
      ghostShape = null;
      skinKey = "";
      ghostKey = "";
      changed = { key: "", areas: [] };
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
    },
    setWire(on: boolean) {
      wire = on;
      faces.material.uniforms.opacity.value = wire ? WIRE_OPACITY : 1;
      faces.material.transparent = wire;
      faces.material.depthWrite = !wire;
      setOutlineWidth();
    },
    /** Where something is selected or moves between the two looks: points round each place, over the whole way. */
    changes(): number[][] {
      if (!build || !shown) return [];
      const { look, to = look } = shown;
      const selected = [...new Set([...look.select, ...to.select])];
      const key = [look.model, to.model, ...selected].join(">");
      if (key !== changed.key) changed = { key, areas: changedAreas(build, shapePositions(build, look.model), shapePositions(build, to.model), selected) };
      return changed.areas;
    },
    /** The points round each drawn face. */
    outlines: (): number[][] => (build && shown ? skin.faces.map((face) => build!.faces[face].flatMap((vertex) => pointAt(positions, vertex))) : []),
    /** Where a part is now: the middle of its face nearest to `at`, or `at` itself when it has none yet. */
    partAt: (groups: string[] | undefined, at: Vec3): Vec3 => (build && shown && groups && partPoint(build, positions, groups, at)) || at,
    /** The outline depends on where the camera is, so it is found again before each drawing. */
    updateOutline(camera: THREE.Camera) {
      if (!build || !shown || outlined === 0) return;
      const eye = group.worldToLocal(camera.position.clone());
      const found = silhouette(build, positions, skin.sides, [eye.x, eye.y, eye.z]);
      const key = found.join("|");
      if (key === outlineKey) return;
      outlineKey = key;
      setLines(outline, endPoints(found, positions));
    },
  };
}
