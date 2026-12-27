import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { boxRound, movedFaces, shapePositions, surfaceFaces, type Build } from "@/lib/build";
import { sameShot, type Shot, type View } from "@/lib/frames";
import { blenderToThree, type Vec3 } from "@/lib/hotspots";
import { arrowGroup, COLOR, floorLines } from "./drawing";
import { FLAT, LENS, lensAt } from "./lens";
import type { Look } from "./model";
import { createRigged } from "./rigged";

export interface Stage {
  setBuild(build: Build | null): void;
  /**
   * Draws `look`. With `to` and `mix` (0 to 1) it draws the blend: the positions move, points and the outline
   * fade, and newly selected parts turn orange one after another.
   */
  show(look: Look, to?: Look, mix?: number): void;
  /** The shape drawn over the model in dashes, only where the two differ. */
  setGhost(shape: string | null): void;
  /** Whether the bones of a rig are drawn. Without them the body looks as it does in a game. */
  showBones(on: boolean): void;
  /** Arrows from the middle of each face that moves between two looks to where it goes. Null takes them away. */
  setArrows(from: Look | null, to?: Look): void;
  /** Glides there in 0.6 s. `instant`, or reduced motion, jumps. */
  look(shot: Shot, instant?: boolean): void;
  /**
   * Puts the camera part way (`mix`) between two shots, for an animation. When the learner turns the model, their
   * angle stays until the shots are two different ones again, and then the camera goes on from that angle. It does the
   * same when they had turned it before the animation. With `fromHere` it goes on from where it is in any case. With
   * reduced motion it jumps. Null ends the animation.
   */
  turn(from: Shot | null, to?: Shot, mix?: number, fromHere?: boolean): void;
  /** Turns the camera slowly around the model, until the learner turns it. */
  setSpin(on: boolean): void;
  /** Turns the model with the keyboard, in degrees to the right and up, or comes `closer`: 0.8 is a fifth nearer. */
  nudge(right: number, up: number, closer?: number): void;
  /** Whether the learner has turned or zoomed the model since the camera last went to a view by itself. */
  isTurned(): boolean;
  /** Where a point is on screen, and whether the model is in front of it. */
  project(at: Vec3): { x: number; y: number; hidden: boolean };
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
/** How long the camera takes from a flat view to the ordinary lens, once the learner turns it out of that view. */
const UNFLATTEN_MS = 300;
/** Turned less than this, a flat view is still straight at its side: the cosine of 1 degree. */
const STRAIGHT = Math.cos(Math.PI / 180);
/** How much nearer and further than what it looks at the camera sees, in metres. */
const DEPTH = 60;
/** Of a spin, in the unit of the controls: 2 is a turn in 30 seconds. */
const SPIN_SPEED = 1.5;
const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Where the camera is: an angle and a distance around the point it looks at, and how flat its lens draws. */
interface Pose {
  /** the distance is that of the ordinary lens. `lensAt` says how much further away a flatter one stands */
  at: THREE.Spherical;
  target: THREE.Vector3;
  flat: number;
}

/** In front, to the right and above, as Blender's default view is. */
const ABOVE = new THREE.Vector3(0.5, 0.5, 1).normalize();
const VIEW_DIRS: Record<View, THREE.Vector3> = {
  above: ABOVE,
  below: new THREE.Vector3(ABOVE.x, -ABOVE.y, ABOVE.z),
  // Straight at one side, as Numpad 1, 3 and 7 look in Blender. Blender's -Y, the front, is +Z here.
  front: new THREE.Vector3(0, 0, 1),
  right: new THREE.Vector3(1, 0, 0),
  // A camera exactly overhead has no upright. This little lean keeps Blender's Y pointing up on the screen.
  top: new THREE.Vector3(0, 1, 0.001).normalize(),
  // From here the front of the model points up on the screen, as with Ctrl + Numpad 7.
  bottom: new THREE.Vector3(0, -1, 0.001).normalize(),
};

/** A box in Blender coordinates, in those of three.js. */
const inThree = ({ min, max }: { min: Vec3; max: Vec3 }) =>
  new THREE.Box3().setFromPoints([min, max].map((corner) => new THREE.Vector3(...blenderToThree(corner))));

/** The three.js side of the viewer. The padding of `host` is room the model stays out of. Throws if WebGL is unavailable. */
export function createStage(host: HTMLElement, events: StageEvents): Stage {
  const renderer = new THREE.WebGLRenderer({ antialias: true, stencil: true }); // the stencil is for `objectOutline`
  const canvas = renderer.domElement;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(COLOR.background);
  canvas.style.cssText = "position:absolute;inset:0;width:100%;height:100%";
  canvas.setAttribute("aria-hidden", "true"); // the host has the words for it, and some screen readers skip a picture with a canvas in it
  host.appendChild(canvas);

  const scene = new THREE.Scene();
  /** Holds everything in Blender coordinates: Z up, and Y away from the camera. */
  const world = new THREE.Group();
  world.rotation.x = -Math.PI / 2;
  scene.add(world);

  const floor = new THREE.Group();
  floor.add(...floorLines());
  const model = createRigged(renderer.getPixelRatio());
  const arrows = arrowGroup();
  world.add(floor, model.group, arrows.group);
  world.updateMatrixWorld(true);

  const camera = new THREE.PerspectiveCamera(LENS, 1, 0.05, 100);
  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.1;
  controls.rotateSpeed = 0.8;
  controls.autoRotateSpeed = SPIN_SPEED;

  let build: Build | null = null;

  /* the camera ----------------------------------------------------------- */
  let shot: Shot = { model: "", view: "above" };
  /** around every shape of the scene of `shot`, so the picture does not jump between steps */
  const bounds = new THREE.Box3();
  /** the same for the scene of most shapes and for that of the shapes in `apart` */
  const scenes = { main: new THREE.Box3(), apart: new THREE.Box3() };
  const sceneOf = (model: string) => (build?.apart?.includes(model) ? scenes.apart : scenes.main);
  let fit = 1;
  /** the furthest the learner can zoom out, with the ordinary lens */
  let widest = 1;
  /** the part of the host that is not padding, in pixels */
  let free = { width: 1, height: 1 };
  /** a camera movement in progress */
  let glide: { start: number; from: Pose; to: Pose } | null = null;
  /**
   * The two shots an animation is between. `taken` is whether the learner has turned the model since:
   * then the camera is theirs.
   */
  let ride: { shots: [Shot, Shot]; from: Pose; to: Pose; taken: boolean } | null = null;

  /** how flat the lens is now, from 0 to 1. See lens.ts */
  let flat = 0;
  let spin = false;
  /** whether the angle is the learner's own */
  let turned = false;
  const setTurned = (next: boolean) => {
    if (next === turned) return;
    turned = next;
    events.onTurned(turned);
  };

  /** What a shot fits in the picture: the whole lesson, or the groups of its closeup. */
  const boxOf = ({ model, closeup }: Shot): THREE.Box3 => {
    const near = build && closeup?.length ? boxRound(build, { shape: model, groups: closeup }) : null;
    return near ? inThree(near) : sceneOf(model);
  };

  /** The distance at which that fits, with the ordinary lens. */
  const fitDistance = (from: Shot = shot): number => {
    const dir = VIEW_DIRS[from.view];
    const box = boxOf(from);
    const center = box.getCenter(new THREE.Vector3());
    const right = new THREE.Vector3().crossVectors(camera.up, dir).normalize();
    const up = new THREE.Vector3().crossVectors(dir, right);
    const tan = Math.tan(THREE.MathUtils.degToRad(LENS) / 2) / (host.clientHeight || 1);
    const { away } = lensAt(FLAT[from.view]);
    let distance = 0;
    for (let i = 0; i < 8; i++) {
      const { min, max } = box;
      const corner = new THREE.Vector3(i & 1 ? max.x : min.x, i & 2 ? max.y : min.y, i & 4 ? max.z : min.z).sub(center);
      const across = Math.max(Math.abs(corner.dot(right)) / free.width, Math.abs(corner.dot(up)) / free.height) / tan;
      distance = Math.max(distance, across * 1.2 + corner.dot(dir) / away); // from far away, a near corner looks no larger
    }
    return distance || 1;
  };

  const homePose = (from: Shot): Pose => {
    const at = new THREE.Spherical().setFromVector3(VIEW_DIRS[from.view]);
    at.radius = fitDistance(from);
    at.theta += THREE.MathUtils.degToRad(from.turn ?? 0);
    const target = boxOf(from).getCenter(new THREE.Vector3());
    if (from.pan) {
      // The camera slides the other way than the picture, across its own right and up.
      const dir = new THREE.Vector3().setFromSpherical(at).normalize();
      const right = new THREE.Vector3().crossVectors(camera.up, dir).normalize();
      const height = 2 * at.radius * Math.tan(THREE.MathUtils.degToRad(LENS) / 2);
      target.addScaledVector(right, -from.pan[0] * height).addScaledVector(dir.cross(right), -from.pan[1] * height);
    }
    return { at, target, flat: FLAT[from.view] };
  };

  const currentPose = (): Pose => {
    const at = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
    at.radius /= lensAt(flat).away;
    return { at, target: controls.target.clone(), flat };
  };

  /** Changes the lens, and nothing else: the camera has to be moved to where that lens stands. */
  const setLens = (next: number) => {
    flat = next;
    camera.fov = lensAt(flat).fov;
  };

  /** Puts the camera part way between two poses, the short way round. */
  const setPose = (from: Pose, to: Pose, mix: number) => {
    const { lerp, euclideanModulo } = THREE.MathUtils;
    const turn = euclideanModulo(to.at.theta - from.at.theta + Math.PI, 2 * Math.PI) - Math.PI;
    const at = new THREE.Spherical(lerp(from.at.radius, to.at.radius, mix), lerp(from.at.phi, to.at.phi, mix), from.at.theta + turn * mix);
    setLens(lerp(from.flat, to.flat, mix));
    at.radius *= lensAt(flat).away;
    controls.target.lerpVectors(from.target, to.target, mix);
    camera.position.setFromSpherical(at).add(controls.target);
  };

  /** How near and how far the learner can zoom. A movement of the camera itself goes where it goes. */
  const setLimits = () => {
    const { away } = lensAt(flat);
    const moving = glide !== null || (ride !== null && !ride.taken && !sameShot(...ride.shots));
    controls.minDistance = moving ? 0 : fit * 0.35 * away;
    controls.maxDistance = moving ? Infinity : widest * away;
  };

  const setFit = () => {
    fit = fitDistance();
    widest = Math.max(fit, fitDistance({ ...shot, closeup: undefined })) * 2; // far enough to see all
  };

  /** Makes a shot the current one, without moving the camera there. */
  const setShot = (next: Shot) => {
    shot = next;
    bounds.copy(sceneOf(shot.model));
    setFit();
    bounds.getCenter(controls.cursor);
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
    setShot(shot);
    const [from, to] = [currentPose(), homePose(shot)];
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

  /** Once the learner turns a flat view, it is no longer straight at a side, and the ordinary lens comes back, as in Blender. */
  const unflatten = (seconds: number) => {
    if (!flat || !turned || glide) return;
    const dir = camera.position.clone().sub(controls.target);
    const straight = Object.entries(FLAT).some(([view, of]) => of && VIEW_DIRS[view as View].dot(dir) > dir.length() * STRAIGHT);
    if (straight && flat === 1) return;
    const before = lensAt(flat).away;
    setLens(Math.max(0, flat - (seconds * 1000) / UNFLATTEN_MS));
    camera.position.copy(controls.target).addScaledVector(dir, lensAt(flat).away / before);
    requestDraw();
  };

  const turn = (from: Shot, to: Shot, mix: number, fromHere: boolean) => {
    if (bounds.isEmpty()) return;
    const [before, calm] = [ride, reducedMotion()];
    if (calm) mix = mix > 0 ? 1 : 0;
    const still = sameShot(from, to);
    if (!before || !sameShot(before.shots[0], from) || !sameShot(before.shots[1], to)) {
      ride = { shots: [from, to], from: homePose(from), to: homePose(to), taken: false };
      if (still) {
        // From a turn that just ended there is almost nothing left to glide.
        ride.taken = before?.taken ?? false;
        if (!ride.taken) {
          shot = to;
          goHome(calm);
        }
      } else {
        // Go on from the learner's angle instead of jumping: they turned the model in the action before, or before the
        // animation started. When it plays again from its start (`before`), it starts from the first shot.
        if (before ? !calm && before.taken : fromHere || (!calm && turned)) ride[mix < 0.5 ? "from" : "to"] = currentPose();
        glide = null;
        setTurned(false);
        setShot(to);
      }
    }
    if (!ride || still || ride.taken) return;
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
  /**
   * Whether the graphics card has compiled the shaders. It does that beside the page, but the page stands still when it
   * draws with one that is not done. So the model waits for all of them, also for those that a later step needs.
   */
  let compiled = false;
  const compile = () => {
    // A part that folds shows both sides of its faces, and that is another shader. See `faces` in model.ts.
    for (const side of [THREE.DoubleSide, THREE.FrontSide]) {
      for (const { faces } of [model.body, model.bones]) faces.material.side = side;
      renderer.compile(scene, camera);
    }
    compiled = false;
  };
  /** three.js has this on a program, and leaves it out of its types. */
  const isDone = (program: object) => (program as { isReady(): boolean }).isReady();
  const draw = () => {
    raf = 0;
    compiled ||= renderer.info.programs!.every(isDone);
    model.group.visible = compiled;
    if (!compiled) requestDraw();
    moveGlide();
    const now = performance.now();
    const passed = Math.min(0.1, (now - drawnAt) / 1000);
    drawnAt = now;
    controls.autoRotate = spin && !turned && !glide;
    unflatten(passed);
    setLimits();
    // While the view is still turning this fires "change", which asks for the next frame.
    controls.update(passed);
    const distance = camera.position.distanceTo(controls.target);
    camera.near = Math.max(0.05, distance - DEPTH);
    camera.far = distance + DEPTH + 40;
    camera.updateProjectionMatrix();
    if (controls.autoRotate) requestDraw(); // a press holds the spin without a "change"
    floor.visible = camera.position.y > 0; // from below, the floor would lie over the model
    model.updateOutline(camera);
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
      setFit();
      const scale = fit / before;
      camera.position.sub(controls.target);
      // A picture that was slid to the side keeps its place too: that is a part of its height, and not a length.
      if (!glide && !ride) {
        const middle = boxOf(shot).getCenter(new THREE.Vector3());
        controls.target.sub(middle).multiplyScalar(scale).add(middle);
      }
      camera.position.multiplyScalar(scale).add(controls.target);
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
    const hit = model.hit(raycaster);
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
      model.setBuild(next);
      if (next) compile();
      ride = null;
      arrows.set([]);
      for (const [name, scene] of Object.entries(scenes)) {
        const all = next && boxRound(next, undefined, name === "apart");
        if (all) scene.copy(inThree(all));
        else scene.makeEmpty();
      }
      bounds.copy(sceneOf(shot.model));
      goHome(true);
      requestDraw();
    },
    show(look, to, mix = 0) {
      model.show(look, to, mix);
      requestDraw();
    },
    setGhost(shape) {
      model.setGhost(shape);
      requestDraw();
    },
    showBones(on) {
      model.showBones(on);
      requestDraw();
    },
    setArrows(from, to) {
      if (!build || model.hasRig()) return; // one bone moves a whole arm, and that many arrows would hide it
      // The surface over a cage moves with every face of it, and one arrow for each small face would hide the model.
      arrows.set(from && to ? movedFaces(build, shapePositions(build, from.model), shapePositions(build, to.model), surfaceFaces(build, to.model)) : []);
      requestDraw();
    },
    look(next, instant = false) {
      if (ride) ride.taken = true;
      shot = next;
      goHome(instant || reducedMotion());
    },
    turn(from, to = from ?? undefined, mix = 0, fromHere = false) {
      if (from === null || to === undefined) ride = null;
      else turn(from, to, mix, fromHere);
    },
    setSpin(on) {
      spin = on;
      requestDraw();
    },
    nudge(right, up, closer = 1) {
      takeOver();
      const from = currentPose();
      const { degToRad, clamp } = THREE.MathUtils;
      const at = new THREE.Spherical(from.at.radius * closer, clamp(from.at.phi - degToRad(up), 0.001, Math.PI - 0.001), from.at.theta + degToRad(right));
      setPose(from, { ...from, at }, 1);
      requestDraw();
    },
    isTurned: () => turned,
    project(at) {
      const point = new THREE.Vector3(...blenderToThree(at));
      const onScreen = point.clone().project(camera);
      const toPoint = point.clone().sub(camera.position);
      const distance = toPoint.length();
      raycaster.set(camera.position, toPoint.normalize());
      const hit = model.cover(raycaster, distance);
      return {
        x: ((onScreen.x + 1) / 2) * host.clientWidth,
        y: ((1 - onScreen.y) / 2) * host.clientHeight,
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
