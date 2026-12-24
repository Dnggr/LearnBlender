import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import {
  faceNormal,
  mixPositions,
  movedEdges,
  movedFaces,
  selectionAt,
  shapePositions,
  silhouette,
  surface,
  triangles,
  type Build,
  type Surface,
} from "@/lib/build";
import type { Mode, SelectMode } from "@/lib/frames";
import { blenderToThree, type Vec3 } from "@/lib/hotspots";
import { jointsOf, selectedParts, type Joints } from "@/lib/selection";
import {
  arrowGroup,
  COLOR,
  EDGE_WIDTH,
  endPoints,
  faceMaterial,
  floorLines,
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

export type ViewName = "above" | "below" | "top" | "front";

export interface Look {
  /** a shape of the build */
  model: string;
  mode: Mode;
  /** what a click selects in Edit Mode; without one there are dots and selected faces */
  selectMode?: SelectMode;
  /** groups that are selected */
  select: string[];
  /** the orange line round a selected object */
  outline: boolean;
  /** groups of faces to show in orange on the solid look, in place of `select` */
  highlight?: string[];
}

export interface Stage {
  setBuild(build: Build | null): void;
  /**
   * Draws `look`. With `to` and `mix` (0 to 1) it draws the blend: the positions move, points and the outline
   * fade, and newly selected parts turn orange one after another.
   */
  show(look: Look, to?: Look, mix?: number): void;
  /** The shape drawn over the model in dashes, only where the two differ. */
  setGhost(shape: string | null): void;
  /** Arrows from the middle of each face that moves between two looks to where it goes. Null takes them away. */
  setArrows(from: Look | null, to?: Look): void;
  /** Sees through the faces, so every edge shows. */
  setWire(on: boolean): void;
  /** Glides there in 0.6 s. `instant`, or reduced motion, jumps. */
  look(view: ViewName, instant?: boolean): void;
  /**
   * Puts the camera part way (`mix`) between two views, for an animation. When the learner turns the model, their
   * angle stays until the views are two different ones again. With reduced motion it jumps. Null ends the animation.
   */
  turn(from: ViewName | null, to?: ViewName, mix?: number): void;
  /** Where a point is on screen, and whether the model is in front of it. */
  project(at: Vec3): { x: number; y: number; hidden: boolean };
  dispose(): void;
}

export interface StageEvents {
  /** a click on the model (a point in three.js space) or on empty space (null) */
  onPick(point: Vec3 | null): void;
  onFrame(): void;
  onContextLost(): void;
}

/** A press that moves further than this is a drag, in pixels. */
const DRAG_SLOP = 6;
const GLIDE_MS = 600;
const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Where the camera is: an angle and a distance around the point it looks at. */
interface Pose {
  at: THREE.Spherical;
  target: THREE.Vector3;
}

/** In front, to the right and above, as Blender's default view is. */
const ABOVE = new THREE.Vector3(0.5, 0.5, 1).normalize();
/** Straight down is a hair off, because the camera needs to know which way is up. */
const VIEW_DIRS: Record<ViewName, THREE.Vector3> = {
  above: ABOVE,
  below: new THREE.Vector3(ABOVE.x, -ABOVE.y, ABOVE.z),
  top: new THREE.Vector3(0, 1, 0.001).normalize(),
  front: new THREE.Vector3(0, 0, 1),
};

/** The three.js side of the viewer. The padding of `host` is room the model stays out of. Throws if WebGL is unavailable. */
export function createStage(host: HTMLElement, events: StageEvents): Stage {
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  const canvas = renderer.domElement;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(COLOR.background);
  canvas.style.cssText = "position:absolute;inset:0;width:100%;height:100%";
  host.appendChild(canvas);

  const scene = new THREE.Scene();
  /** Holds everything in Blender coordinates: Z up, and Y away from the camera. */
  const world = new THREE.Group();
  world.rotation.x = -Math.PI / 2;
  scene.add(world);

  const floor = new THREE.Group();
  floor.add(...floorLines());
  /** The parts of the model. Which of them show depends on the look. */
  const faces = new THREE.Mesh(new THREE.BufferGeometry(), faceMaterial());
  faces.renderOrder = ORDER.faces;
  const points = new THREE.Points(new THREE.BufferGeometry(), pointMaterial(renderer.getPixelRatio()));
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
  const model = new THREE.Group();
  model.visible = false;
  const arrows = arrowGroup();
  model.add(faces, points, edges, selectedEdges, pickedEdges, outline, ghost, arrows.group);
  world.add(floor, model);
  world.updateMatrixWorld(true);

  const camera = new THREE.PerspectiveCamera(32, 1, 0.05, 100);
  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.1;
  controls.rotateSpeed = 0.8;

  /* what is shown ------------------------------------------------------- */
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
    model.visible = build !== null && shown !== null;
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
    requestDraw();
  };

  /** The outline depends on where the camera is, so it is found again before each drawing. */
  const updateOutline = () => {
    if (!build || outlined === 0) return;
    const eye = world.worldToLocal(camera.position.clone());
    const found = silhouette(build, positions, skin.sides, [eye.x, eye.y, eye.z]);
    const key = found.join("|");
    if (key === outlineKey) return;
    outlineKey = key;
    setLines(outline, endPoints(found, positions));
  };

  /* the camera ----------------------------------------------------------- */
  let view: ViewName = "above";
  /** around every shape of the lesson, so the picture does not jump between steps */
  const bounds = new THREE.Box3();
  let fit = 1;
  /** the part of the host that is not padding, in pixels */
  let free = { width: 1, height: 1 };
  /** a camera movement in progress */
  let glide: { start: number; from: Pose; to: Pose } | null = null;
  /**
   * The two views an animation is between. `taken` is whether the learner has turned the model since:
   * then the camera is theirs.
   */
  let ride: { views: [ViewName, ViewName]; from: Pose; to: Pose; taken: boolean } | null = null;

  /** The distance at which the whole lesson fits when seen from a view. */
  const fitDistance = (from: ViewName = view): number => {
    const dir = VIEW_DIRS[from];
    const center = bounds.getCenter(new THREE.Vector3());
    const right = new THREE.Vector3().crossVectors(camera.up, dir).normalize();
    const up = new THREE.Vector3().crossVectors(dir, right);
    const tan = Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) / (host.clientHeight || 1);
    let distance = 0;
    for (let i = 0; i < 8; i++) {
      const { min, max } = bounds;
      const corner = new THREE.Vector3(i & 1 ? max.x : min.x, i & 2 ? max.y : min.y, i & 4 ? max.z : min.z).sub(center);
      const across = Math.max(Math.abs(corner.dot(right)) / free.width, Math.abs(corner.dot(up)) / free.height) / tan;
      distance = Math.max(distance, across * 1.2 + corner.dot(dir));
    }
    return distance || 1;
  };

  const home = () => bounds.getCenter(new THREE.Vector3());

  const homePose = (from: ViewName): Pose => {
    const at = new THREE.Spherical().setFromVector3(VIEW_DIRS[from]);
    at.radius = fitDistance(from);
    return { at, target: home() };
  };

  const currentPose = (): Pose => ({
    at: new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target)),
    target: controls.target.clone(),
  });

  /** Puts the camera part way between two poses, the short way round. */
  const setPose = (from: Pose, to: Pose, mix: number) => {
    const { lerp, euclideanModulo } = THREE.MathUtils;
    const turn = euclideanModulo(to.at.theta - from.at.theta + Math.PI, 2 * Math.PI) - Math.PI;
    const at = new THREE.Spherical(lerp(from.at.radius, to.at.radius, mix), lerp(from.at.phi, to.at.phi, mix), from.at.theta + turn * mix);
    controls.target.lerpVectors(from.target, to.target, mix);
    camera.position.setFromSpherical(at).add(controls.target);
  };

  const setLimits = () => {
    controls.minDistance = fit * 0.35;
    controls.maxDistance = fit * 2;
  };

  /** Makes a view the current one, without moving the camera there. */
  const setView = (next: ViewName) => {
    view = next;
    fit = fitDistance();
    setLimits();
    controls.cursor.copy(home());
    controls.maxTargetRadius = bounds.getSize(new THREE.Vector3()).length() / 2; // so panning can't lose the model
    stopTurning();
  };

  /** Takes the turning that is left from the last drag out of the controls. */
  const stopTurning = () => {
    const position = camera.position.clone();
    const target = controls.target.clone();
    // Without damping, `update` applies all that is left at once. The camera goes back to where it was after that.
    controls.enableDamping = false;
    controls.update();
    controls.enableDamping = true;
    camera.position.copy(position);
    controls.target.copy(target);
  };

  const goHome = (instant: boolean) => {
    glide = null;
    if (bounds.isEmpty()) return;
    setView(view);
    const [from, to] = [currentPose(), homePose(view)];
    if (instant) setPose(from, to, 1);
    else glide = { start: performance.now(), from, to };
    requestDraw();
  };

  const moveGlide = () => {
    if (!glide) return;
    const t = Math.min(1, (performance.now() - glide.start) / GLIDE_MS);
    setPose(glide.from, glide.to, THREE.MathUtils.smoothstep(t, 0, 1));
    if (t === 1) glide = null;
    else requestDraw();
  };

  const turn = (from: ViewName, to: ViewName, mix: number) => {
    if (bounds.isEmpty()) return;
    const [before, calm] = [ride, reducedMotion()];
    if (calm) mix = mix > 0 ? 1 : 0;
    if (before?.views[0] !== from || before.views[1] !== to) {
      ride = { views: [from, to], from: homePose(from), to: homePose(to), taken: false };
      if (from === to) {
        // From a turn that just ended there is almost nothing left to glide.
        ride.taken = before?.taken ?? false;
        if (!ride.taken) {
          view = to;
          goHome(calm);
        }
      } else {
        // Go on from the learner's angle instead of jumping.
        if (!calm && before?.taken) ride[mix < 0.5 ? "from" : "to"] = currentPose();
        glide = null;
        setView(to);
      }
    }
    if (!ride || from === to || ride.taken) return;
    setPose(ride.from, ride.to, mix);
    requestDraw();
  };

  /** The learner turns the model, and nothing else may move the camera now. */
  const takeOver = () => {
    glide = null;
    if (ride) ride.taken = true;
  };

  /* drawing: only when something changed --------------------------------- */
  let raf = 0;
  const draw = () => {
    raf = 0;
    moveGlide();
    controls.update(); // while the view is still turning this fires "change", which asks for the next frame
    floor.visible = camera.position.y > 0; // from below, the floor would lie over the model
    updateOutline();
    renderer.render(scene, camera);
    events.onFrame();
  };
  function requestDraw() {
    if (!raf) raf = requestAnimationFrame(draw);
  }
  controls.addEventListener("change", requestDraw);

  const resize = () => {
    const width = host.clientWidth || 1;
    const height = host.clientHeight || 1;
    const { paddingLeft, paddingRight, paddingTop, paddingBottom } = getComputedStyle(host);
    const [left, right, top, bottom] = [paddingLeft, paddingRight, paddingTop, paddingBottom].map(parseFloat);
    free = { width: Math.max(1, width - left - right), height: Math.max(1, height - top - bottom) };
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    // Moves the middle of the picture to the middle of the free part.
    camera.setViewOffset(width, height, (right - left) / 2, (bottom - top) / 2, width, height);
    if (!bounds.isEmpty()) {
      // keep the angle and zoom, also of a movement in progress
      const before = fit;
      fit = fitDistance();
      setLimits();
      const scale = fit / before;
      camera.position.sub(controls.target).multiplyScalar(scale).add(controls.target);
      for (const pose of [glide?.from, glide?.to, ride?.from, ride?.to]) if (pose) pose.at.radius *= scale;
    }
    // Resizing clears the canvas, so draw in the same frame instead of flashing empty.
    cancelAnimationFrame(raf);
    draw();
  };
  const observer = new ResizeObserver(resize);
  observer.observe(host);

  /* clicking the model ---------------------------------------------------- */
  const raycaster = new THREE.Raycaster();
  const firstHit = () => (model.visible ? raycaster.intersectObject(faces, false)[0] : undefined);
  /** `tap` turns false when it can't be a tap any more, `moved` true when it turns or moves the model */
  let press: { id: number; x: number; y: number; tap: boolean; moved: boolean } | null = null;
  const onDown = (e: PointerEvent) => {
    if (e.isPrimary) press = { id: e.pointerId, x: e.clientX, y: e.clientY, tap: e.button === 0, moved: false };
    else if (press) {
      // a second finger means pinch or pan
      press.tap = false;
      press.moved = true;
      takeOver();
    }
  };
  const onMove = (e: PointerEvent) => {
    if (!press) return;
    if (press.id === e.pointerId && Math.hypot(e.clientX - press.x, e.clientY - press.y) > DRAG_SLOP) {
      press.tap = false;
      press.moved = true;
    }
    // A press that hardly moves may still be a tap, so it leaves the camera alone.
    if (press.moved) takeOver();
  };
  const onUp = (e: PointerEvent) => {
    if (press?.id !== e.pointerId) return;
    const { tap } = press;
    press = null;
    if (!tap) return;
    const box = canvas.getBoundingClientRect();
    const at = new THREE.Vector2(((e.clientX - box.left) / box.width) * 2 - 1, 1 - ((e.clientY - box.top) / box.height) * 2);
    raycaster.setFromCamera(at, camera);
    const hit = firstHit();
    events.onPick(hit ? hit.point.toArray() : null);
  };
  const onCancel = () => {
    press = null;
  };
  canvas.addEventListener("pointerdown", onDown);
  canvas.addEventListener("pointermove", onMove);
  canvas.addEventListener("pointerup", onUp);
  canvas.addEventListener("pointercancel", onCancel);
  canvas.addEventListener("wheel", takeOver, { passive: true });
  canvas.addEventListener("webglcontextlost", events.onContextLost);

  return {
    setBuild(next) {
      build = next;
      shown = null; // it may name shapes the new build does not have
      ghostShape = null;
      skinKey = "";
      ghostKey = "";
      ride = null;
      arrows.set([]);
      bounds.makeEmpty();
      for (const name of Object.keys(next?.shapes ?? {})) {
        const at = shapePositions(next!, name);
        for (let i = 0; i < at.length; i += 3) bounds.expandByPoint(new THREE.Vector3(...blenderToThree([at[i], at[i + 1], at[i + 2]])));
      }
      goHome(true);
      rebuild();
      requestDraw();
    },
    show(look, to, mix = 0) {
      shown = { look, to, mix };
      rebuild();
    },
    setGhost(shape) {
      ghostShape = shape;
      updateGhost();
      requestDraw();
    },
    setArrows(from, to) {
      if (!build) return;
      arrows.set(from && to ? movedFaces(build, shapePositions(build, from.model), shapePositions(build, to.model)) : []);
      requestDraw();
    },
    setWire(on) {
      wire = on;
      faces.material.uniforms.opacity.value = wire ? WIRE_OPACITY : 1;
      faces.material.transparent = wire;
      faces.material.depthWrite = !wire;
      setOutlineWidth();
      requestDraw();
    },
    look(next, instant = false) {
      if (ride) ride.taken = true;
      view = next;
      goHome(instant || reducedMotion());
    },
    turn(from, to = from ?? undefined, mix = 0) {
      if (from === null || to === undefined) ride = null;
      else turn(from, to, mix);
    },
    project(at) {
      const point = new THREE.Vector3(...blenderToThree(at));
      const toPoint = point.clone().sub(camera.position);
      const distance = toPoint.length();
      raycaster.set(camera.position, toPoint.normalize());
      const hit = wire ? undefined : firstHit();
      const p = point.project(camera);
      return {
        x: ((p.x + 1) / 2) * host.clientWidth,
        y: ((1 - p.y) / 2) * host.clientHeight,
        hidden: hit !== undefined && hit.distance < distance - 0.02,
      };
    },
    dispose() {
      cancelAnimationFrame(raf);
      observer.disconnect();
      canvas.removeEventListener("webglcontextlost", events.onContextLost);
      controls.dispose();
      arrows.dispose();
      world.traverse((object) => {
        if (!(object instanceof THREE.Mesh || object instanceof THREE.Points)) return;
        object.geometry.dispose();
        object.material.dispose();
      });
      renderer.dispose();
      // free the WebGL context now instead of waiting for garbage collection (browsers cap how many can be open)
      if (!renderer.getContext().isContextLost()) renderer.forceContextLoss();
      canvas.remove();
    },
  };
}
