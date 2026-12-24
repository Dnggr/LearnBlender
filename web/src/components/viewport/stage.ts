import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import {
  drawnFaces,
  edgeSides,
  faceNormal,
  groupFaces,
  mixPositions,
  movedEdges,
  shapePositions,
  silhouette,
  triangles,
  type Build,
  type EdgeSides,
} from "@/lib/build";
import type { Mode } from "@/lib/frames";
import { blenderToThree, type Vec3 } from "@/lib/hotspots";
import {
  COLOR,
  cornerKey,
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
  setAttributes,
  setLines,
  WIRE_OPACITY,
} from "./drawing";

export type ViewName = "above" | "below" | "top" | "front";

export interface Look {
  /** a shape of the build */
  model: string;
  mode: Mode;
  /** groups of faces that are selected */
  select: string[];
  /** the orange line round a selected object */
  outline: boolean;
  /** groups of faces to show in orange on the solid look, in place of `select` */
  highlight?: string[];
}

export interface Stage {
  setBuild(build: Build | null): void;
  /** Draws `look`. With `to` and `mix` (0 to 1) it draws the blend: the positions move. */
  show(look: Look, to?: Look, mix?: number): void;
  /** The shape drawn over the model in dashes, only where the two differ. */
  setGhost(shape: string | null): void;
  /** Sees through the faces, so every edge shows. */
  setWire(on: boolean): void;
  /** Glides there in 0.6 s. `instant`, or reduced motion, jumps. */
  look(view: ViewName, instant?: boolean): void;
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
  model.add(faces, points, edges, selectedEdges, outline, ghost);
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
  /** the shown positions, and the edges the outline is chosen from */
  let positions: Float32Array = new Float32Array();
  let sides: EdgeSides[] = [];
  let outlined = false;
  /** the edges in the outline now, to notice when it changes */
  let outlineKey = "";

  /** Works out the picture again from the state above. */
  const rebuild = () => {
    model.visible = build !== null && shown !== null;
    if (!build || !shown) return;
    const { look, to, mix } = shown;
    positions = shapePositions(build, look.model);
    if (to) mixPositions(positions, shapePositions(build, to.model), mix, positions);
    // The mode and the selection change at the end of the blend.
    const style = to && mix >= 1 ? to : look;
    const editing = style.mode === "edit" && !style.highlight;
    const drawn = drawnFaces(build, positions);
    const selected = groupFaces(build, style.highlight ?? style.select);

    const split = triangles(build, drawn);
    const normals = new Map(drawn.map((face) => [face, faceNormal(build!.faces[face], positions)]));
    const perCorner = split.face.flatMap((face) => [face, face, face]);
    setAttributes(faces, {
      position: { values: split.index.flatMap((vertex) => pointAt(positions, vertex)), size: 3 },
      normal: { values: perCorner.flatMap((face) => normals.get(face)!), size: 3 },
      selected: { values: perCorner.map((face) => (selected.has(face) ? 1 : 0)), size: 1 },
    });

    sides = edgeSides(build, positions);
    setLines(edges, endPoints(sides.map(({ edge }) => edge), positions));
    const selectedSides = sides.filter((side) => editing && side.faces.some((face) => selected.has(face)));
    setLines(selectedEdges, endPoints(selectedSides.map(({ edge }) => edge), positions));

    // Every corner of a drawn face is the end of an edge.
    const cornersOf = (from: EdgeSides[]) =>
      new Map(from.flatMap(({ edge }) => edge).map((vertex) => [cornerKey(pointAt(positions, vertex)), pointAt(positions, vertex)]));
    const selectedCorners = cornersOf(selectedSides);
    const corners = [...cornersOf(sides)];
    points.visible = editing;
    setAttributes(points, {
      position: { values: corners.flatMap(([, point]) => point), size: 3 },
      selected: { values: corners.map(([key]) => (selectedCorners.has(key) ? 1 : 0)), size: 1 },
    });

    outlined = style.outline;
    outline.visible = false;
    outlineKey = "";
    if (ghostShape === null) setLines(ghost, []);
    else {
      const goal = shapePositions(build, ghostShape);
      setLines(ghost, endPoints(movedEdges(build, positions, goal), goal));
    }
    requestDraw();
  };

  /** The outline depends on where the camera is, so it is found again before each drawing. */
  const updateOutline = () => {
    if (!build || !outlined) return;
    const eye = world.worldToLocal(camera.position.clone());
    const found = silhouette(build, positions, sides, [eye.x, eye.y, eye.z]);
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
  /** a camera movement in progress, as angles and distances around the middle of the picture */
  let glide: { start: number; from: THREE.Spherical; to: THREE.Spherical; fromTarget: THREE.Vector3; toTarget: THREE.Vector3 } | null = null;

  /** The distance at which the whole lesson fits when seen from the current view. */
  const fitDistance = (): number => {
    const dir = VIEW_DIRS[view];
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

  const setLimits = () => {
    controls.minDistance = fit * 0.35;
    controls.maxDistance = fit * 2;
  };

  /** Takes the turning that is left from the last drag out of the controls. */
  const stopTurning = () => {
    controls.enableDamping = false;
    controls.update();
    controls.enableDamping = true;
  };

  const goHome = (instant: boolean) => {
    glide = null;
    if (bounds.isEmpty()) return;
    fit = fitDistance();
    setLimits();
    const home = bounds.getCenter(new THREE.Vector3());
    controls.cursor.copy(home);
    controls.maxTargetRadius = bounds.getSize(new THREE.Vector3()).length() / 2; // so panning can't lose the model
    stopTurning();
    const to = new THREE.Spherical().setFromVector3(VIEW_DIRS[view]);
    to.radius = fit;
    if (instant) {
      controls.target.copy(home);
      camera.position.setFromSpherical(to).add(home);
    } else {
      const from = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
      // the short way round
      to.theta = from.theta + THREE.MathUtils.euclideanModulo(to.theta - from.theta + Math.PI, 2 * Math.PI) - Math.PI;
      glide = { start: performance.now(), from, to, fromTarget: controls.target.clone(), toTarget: home };
    }
    requestDraw();
  };

  const moveGlide = () => {
    if (!glide) return;
    const t = Math.min(1, (performance.now() - glide.start) / GLIDE_MS);
    const eased = THREE.MathUtils.smoothstep(t, 0, 1);
    const { from, to } = glide;
    const at = new THREE.Spherical(
      THREE.MathUtils.lerp(from.radius, to.radius, eased),
      THREE.MathUtils.lerp(from.phi, to.phi, eased),
      THREE.MathUtils.lerp(from.theta, to.theta, eased),
    );
    controls.target.lerpVectors(glide.fromTarget, glide.toTarget, eased);
    camera.position.setFromSpherical(at).add(controls.target);
    if (t === 1) glide = null;
    else requestDraw();
  };
  controls.addEventListener("start", () => {
    glide = null; // the learner takes over
  });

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
    if (glide) goHome(true);
    else if (!bounds.isEmpty()) {
      // keep the learner's own angle and zoom
      const before = fit;
      fit = fitDistance();
      setLimits();
      camera.position.sub(controls.target).multiplyScalar(fit / before).add(controls.target);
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
  let press: { id: number; x: number; y: number } | null = null;
  const onDown = (e: PointerEvent) => {
    // a second finger means pinch or pan
    press = e.isPrimary && e.button === 0 ? { id: e.pointerId, x: e.clientX, y: e.clientY } : null;
  };
  const onMove = (e: PointerEvent) => {
    if (press?.id === e.pointerId && Math.hypot(e.clientX - press.x, e.clientY - press.y) > DRAG_SLOP) press = null;
  };
  const onUp = (e: PointerEvent) => {
    if (press?.id !== e.pointerId) return;
    press = null;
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
  canvas.addEventListener("webglcontextlost", events.onContextLost);

  return {
    setBuild(next) {
      build = next;
      shown = null; // it may name shapes the new build does not have
      ghostShape = null;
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
      rebuild();
    },
    setWire(on) {
      wire = on;
      faces.material.uniforms.opacity.value = wire ? WIRE_OPACITY : 1;
      faces.material.transparent = wire;
      faces.material.depthWrite = !wire;
      // Without solid faces over it, the outline shows at its whole width.
      outline.material.linewidth = wire ? OUTLINE_WIDTH : OUTLINE_WIDTH * 2;
      requestDraw();
    },
    look(next, instant = false) {
      view = next;
      goHome(instant || window.matchMedia("(prefers-reduced-motion: reduce)").matches);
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
