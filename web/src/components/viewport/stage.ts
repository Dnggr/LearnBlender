import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { movedFaces, shapePositions, type Build } from "@/lib/build";
import type { Box } from "@/lib/cardPlace";
import { blenderToThree, type Vec3 } from "@/lib/hotspots";
import { arrowGroup, COLOR, floorLines } from "./drawing";
import { createModel, type Look } from "./model";

export type ViewName = "above" | "below" | "top" | "front";

export interface Stage {
  setBuild(build: Build | null): void;
  /**
   * Draws `look`. With `to` and `mix` (0 to 1) it draws the blend: the positions move, points and the outline
   * fade, and newly selected parts turn orange one after another.
   */
  show(look: Look, to?: Look, mix?: number): void;
  /** The shape drawn over the model in dashes, only where the two differ. */
  setGhost(shape: string | null): void;
  /**
   * With a look, the picture left of `split` (0 to 1 of its width) shows `before` and the rest what `show` was given,
   * from the same camera. Null ends it.
   */
  setCompare(before: Look | null, split: number): void;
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
  /** Turns the camera slowly round the model, until the learner turns it. */
  setSpin(on: boolean): void;
  /** Whether the learner has turned or zoomed the model since the camera last went to a view by itself. */
  isTurned(): boolean;
  /** Whether the camera looks up at the model. */
  isBelow(): boolean;
  /** Where a point is on screen, and whether the model is in front of it. */
  project(at: Vec3): { x: number; y: number; hidden: boolean };
  /** Where a part is on the shape that shows now, for its faces and the place it has when finished. */
  partAt(groups: string[] | undefined, at: Vec3): Vec3;
  /**
   * The boxes on screen round what changes in the look or the blend on show, and round each face of the model, and
   * where `at` is. While the camera moves by itself, all of them are as they will be when it stops.
   */
  boxes(at: Vec3): { change: Box[]; model: Box[]; at: { x: number; y: number } };
  dispose(): void;
}

export interface StageEvents {
  /** a click on the model (a point in three.js space) or on empty space (null) */
  onPick(point: Vec3 | null): void;
  onFrame(): void;
  /** the learner turned the model (true), or the camera is back at a view (false) */
  onTurned(turned: boolean): void;
  onContextLost(): void;
}

/** A press that moves further than this is a drag, in pixels. */
const DRAG_SLOP = 6;
const GLIDE_MS = 600;
/** Of a spin, in the unit of the controls: 2 is a turn in 30 seconds. */
const SPIN_SPEED = 1.5;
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
  const model = createModel(renderer.getPixelRatio());
  /** what the picture is compared with */
  const other = createModel(renderer.getPixelRatio());
  const models = [model, other];
  const arrows = arrowGroup();
  world.add(floor, ...models.map(({ group }) => group), arrows.group);
  world.updateMatrixWorld(true);

  const camera = new THREE.PerspectiveCamera(32, 1, 0.05, 100);
  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.1;
  controls.rotateSpeed = 0.8;
  controls.autoRotateSpeed = SPIN_SPEED;

  let build: Build | null = null;
  let wire = false;
  let compare: { before: Look; split: number } | null = null;

  /* the camera ----------------------------------------------------------- */
  let view: ViewName = "above";
  /** around every shape of the lesson, so the picture does not jump between steps */
  const bounds = new THREE.Box3();
  let fit = 1;
  /** the part of the host that is not padding, in pixels */
  let free = { width: 1, height: 1 };
  /** all of the host */
  let size = { width: 1, height: 1 };
  /** a camera movement in progress */
  let glide: { start: number; from: Pose; to: Pose } | null = null;
  /**
   * The two views an animation is between. `taken` is whether the learner has turned the model since:
   * then the camera is theirs.
   */
  let ride: { views: [ViewName, ViewName]; from: Pose; to: Pose; taken: boolean } | null = null;

  let spin = false;
  /** whether the angle is the learner's own */
  let turned = false;
  const setTurned = (next: boolean) => {
    if (next === turned) return;
    turned = next;
    events.onTurned(turned);
  };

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
    setTurned(false);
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
        setTurned(false);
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
    setTurned(true);
  };

  /* drawing: only when something changed --------------------------------- */
  let raf = 0;
  let drawnAt = 0;
  /** The same picture twice, each time only one side of the line, with another model in it. */
  const drawHalves = (split: number) => {
    const [width, height] = [host.clientWidth, host.clientHeight];
    const line = Math.round(width * split);
    renderer.setScissorTest(true);
    const drawHalf = (half: typeof model, left: number, right: number) => {
      if (right <= left) return;
      for (const each of models) each.group.visible = each === half;
      renderer.setScissor(left, 0, right - left, height);
      renderer.render(scene, camera);
    };
    drawHalf(other, 0, line);
    drawHalf(model, line, width);
    renderer.setScissorTest(false);
    model.group.visible = true;
    other.group.visible = false;
  };
  const draw = () => {
    raf = 0;
    moveGlide();
    const now = performance.now();
    controls.autoRotate = spin && !turned && !glide;
    // While the view is still turning this fires "change", which asks for the next frame.
    controls.update(Math.min(0.1, (now - drawnAt) / 1000));
    drawnAt = now;
    if (controls.autoRotate) requestDraw(); // a press holds the spin without a "change"
    floor.visible = camera.position.y > 0; // from below, the floor would lie over the model
    for (const each of compare ? models : [model]) each.updateOutline(camera);
    if (compare) drawHalves(compare.split);
    else renderer.render(scene, camera);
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
    size = { width, height };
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
  const firstHit = (of = model) => (of === other || of.group.visible ? raycaster.intersectObject(of.faces, false)[0] : undefined);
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
    const hit = firstHit(compare && e.clientX - box.left < box.width * compare.split ? other : model);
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

  /** the camera as it will be after a movement in progress */
  const ahead = camera.clone();
  const cameraAtRest = () => {
    const turning = ride && !ride.taken && ride.views[0] !== ride.views[1];
    const goal = glide?.to ?? (turning ? ride!.to : null);
    if (!goal) return camera;
    ahead.copy(camera);
    ahead.position.setFromSpherical(goal.at).add(goal.target);
    ahead.lookAt(goal.target);
    ahead.updateMatrixWorld();
    return ahead;
  };

  const toScreen = (at: Vec3, from = camera) => {
    const { x, y } = new THREE.Vector3(...blenderToThree(at)).project(from);
    return { x: ((x + 1) / 2) * size.width, y: ((1 - y) / 2) * size.height };
  };

  return {
    setBuild(next) {
      build = next;
      compare = null;
      models.forEach((each) => each.setBuild(next));
      ride = null;
      arrows.set([]);
      bounds.makeEmpty();
      for (const name of Object.keys(next?.shapes ?? {})) {
        const at = shapePositions(next!, name);
        for (let i = 0; i < at.length; i += 3) bounds.expandByPoint(new THREE.Vector3(...blenderToThree([at[i], at[i + 1], at[i + 2]])));
      }
      goHome(true);
      requestDraw();
    },
    show(look, to, mix = 0) {
      model.show(look, to, mix);
      requestDraw();
    },
    setGhost(shape) {
      models.forEach((each) => each.setGhost(shape));
      requestDraw();
    },
    setCompare(before, split) {
      if (before && before !== compare?.before) other.show(before);
      compare = before && { before, split };
      other.group.visible = false; // only `drawHalves` shows it
      requestDraw();
    },
    setArrows(from, to) {
      if (!build) return;
      arrows.set(from && to ? movedFaces(build, shapePositions(build, from.model), shapePositions(build, to.model)) : []);
      requestDraw();
    },
    setWire(on) {
      wire = on;
      models.forEach((each) => each.setWire(on));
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
    setSpin(on) {
      spin = on;
      requestDraw();
    },
    isTurned: () => turned,
    partAt: model.partAt,
    boxes(at) {
      const from = cameraAtRest();
      const around = (points: number[]): Box => {
        const box = { left: Infinity, top: Infinity, right: -Infinity, bottom: -Infinity };
        for (let i = 0; i < points.length; i += 3) {
          const { x, y } = toScreen([points[i], points[i + 1], points[i + 2]], from);
          box.left = Math.min(box.left, x);
          box.right = Math.max(box.right, x);
          box.top = Math.min(box.top, y);
          box.bottom = Math.max(box.bottom, y);
        }
        return box;
      };
      return { change: model.changes().map(around), model: model.outlines().map(around), at: toScreen(at, from) };
    },
    isBelow: () => camera.position.y < controls.target.y,
    project(at) {
      const point = new THREE.Vector3(...blenderToThree(at));
      const toPoint = point.clone().sub(camera.position);
      const distance = toPoint.length();
      raycaster.set(camera.position, toPoint.normalize());
      const hit = wire ? undefined : firstHit();
      return {
        ...toScreen(at),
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
