"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { blenderToThree, nearestHotspot, type Vec3 } from "@/lib/hotspots";
import type { Hotspot, Step } from "@/lib/lessons";
import { quadEdges } from "@/lib/quadEdges";

interface ModelViewProps {
  url: string;
  /** must be memoised or constant: the dots are placed again when it changes */
  hotspots: Hotspot[];
  selectedId: string | null;
  /** hotspots of this step stand out */
  stepId?: string;
  onSelect(id: string | null): void;
  /** describes the picture for screen readers */
  label: string;
  /** the number on each dot, by hotspot id; without it dots count from 1 */
  numbers?: Record<string, number>;
  /** sets the height, of which the four view buttons need 11rem; style `data-failed:` for when there is no picture to show */
  className?: string;
  /** where the camera starts */
  view?: Step["view"];
}

/** How far from a pick point a click on the model still counts, in metres. */
const PICK_DISTANCE = 0.5;
/** How often the viewer starts again after the browser takes its WebGL context away. */
const MAX_RESTARTS = 3;
/** A press that moves further than this is a drag, in pixels. */
const DRAG_SLOP = 6;
/** In front, to the right and above, as Blender's default view is. */
const DEFAULT_DIR = new THREE.Vector3(0.5, 0.5, 1).normalize();
/** The views the buttons offer. Straight down is a hair off, because the camera needs to know which way is up. */
type View = "top" | "front" | "below";
const VIEW_DIRS: Record<View, THREE.Vector3> = {
  top: new THREE.Vector3(0, 1, 0.001).normalize(),
  front: new THREE.Vector3(0, 0, 1),
  below: new THREE.Vector3(DEFAULT_DIR.x, -DEFAULT_DIR.y, DEFAULT_DIR.z),
};
const VIEW_BUTTONS: { label: string; view: View }[] = [
  { label: "Top", view: "top" },
  { label: "Front", view: "front" },
  { label: "Below", view: "below" },
];
/** The solution scripts give this material to faces the learner should select. They glow. */
const SELECTED_MATERIAL = "Selected";

interface Stage {
  /** Replaces the model and frames it from its starting view. Null leaves the stage empty. */
  show(model: THREE.Object3D | null, view?: View): void;
  /** Goes to another view of the same model; undefined is the default one. */
  look(view?: View): void;
  /** Where a point is on screen, and whether the model is in front of it. */
  project(at: Vec3): { x: number; y: number; hidden: boolean };
  dispose(): void;
}

interface StageEvents {
  /** a click on the model (a point in three.js space) or on empty space (null) */
  onPick(point: Vec3 | null): void;
  onFrame(): void;
  onContextLost(): void;
}

function disposeModel(model: THREE.Object3D) {
  model.traverse((o) => {
    if (!(o instanceof THREE.Mesh || o instanceof THREE.LineSegments)) return;
    o.geometry.dispose();
    for (const m of [o.material].flat()) m.dispose();
  });
}

/** Blender-style looks: edge lines on every mesh (with the faces moved back a little so they stay clean) and glowing selected faces. */
function dressModel(model: THREE.Object3D) {
  const meshes: THREE.Mesh[] = [];
  model.traverse((o) => {
    if (o instanceof THREE.Mesh) meshes.push(o);
  });
  for (const mesh of meshes) {
    for (const m of [mesh.material].flat() as THREE.MeshStandardMaterial[]) {
      if (m.name === SELECTED_MATERIAL) m.emissive.copy(m.color).multiplyScalar(0.5);
      m.polygonOffset = true;
      m.polygonOffsetFactor = 1;
      m.polygonOffsetUnits = 1;
    }
    if (!mesh.geometry.index) continue;
    const lines = new THREE.BufferGeometry();
    const points = quadEdges(mesh.geometry.attributes.position.array, mesh.geometry.index.array);
    lines.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
    mesh.add(new THREE.LineSegments(lines, new THREE.LineBasicMaterial({ color: 0x1a0f06, transparent: true, opacity: 0.75 })));
  }
}

/** The three.js side of the viewer. Throws if WebGL is unavailable. */
function createStage(host: HTMLElement, events: StageEvents): Stage {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  const canvas = renderer.domElement;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NeutralToneMapping;
  canvas.style.cssText = "display:block;width:100%;height:100%";
  host.appendChild(canvas);

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  const environment = pmrem.fromScene(room, 0.04);
  room.dispose(); // only needed to bake the lighting
  scene.environment = environment.texture;
  scene.environmentIntensity = 0.35;

  scene.add(new THREE.HemisphereLight(0xffffff, 0x8890a8, 1));

  // Blender's floor: a faint grid at height 0, 0.5 m apart
  const floor = new THREE.GridHelper(6, 12, 0x8b93a7, 0x8b93a7);
  floor.material.transparent = true;
  floor.material.opacity = 0.16;
  floor.material.depthWrite = false;
  scene.add(floor);

  const camera = new THREE.PerspectiveCamera(32, 1, 0.05, 100);
  // The main light travels with the camera, so the underside is as readable as the top.
  const key = new THREE.DirectionalLight(0xffffff, 1.9);
  key.position.set(-1.5, 2.5, 3);
  camera.add(key, key.target);
  scene.add(camera);

  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.1;
  controls.rotateSpeed = 0.8;

  let model: THREE.Object3D | null = null;
  let homeDir = DEFAULT_DIR;
  let fit = 1;

  /* drawing: only when something changed ------------------------------- */
  let raf = 0;
  const draw = () => {
    raf = 0;
    controls.update(); // while the view is still gliding this fires "change", which asks for the next frame
    renderer.render(scene, camera);
    events.onFrame();
  };
  const requestDraw = () => {
    if (!raf) raf = requestAnimationFrame(draw);
  };
  controls.addEventListener("change", requestDraw);

  /** The distance at which the whole bounding box fits when seen from homeDir. */
  const fitDistance = (box: THREE.Box3): number => {
    const center = box.getCenter(new THREE.Vector3());
    const right = new THREE.Vector3().crossVectors(camera.up, homeDir).normalize();
    const up = new THREE.Vector3().crossVectors(homeDir, right);
    const tanV = Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2);
    const tanH = tanV * camera.aspect;
    let distance = 0;
    for (let i = 0; i < 8; i++) {
      const corner = new THREE.Vector3(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z).sub(center);
      const across = Math.max(Math.abs(corner.dot(right)) / tanH, Math.abs(corner.dot(up)) / tanV);
      distance = Math.max(distance, across * 1.2 + corner.dot(homeDir));
    }
    return distance || 1;
  };

  const frameModel = () => {
    if (!model) return;
    const box = new THREE.Box3().setFromObject(model);
    fit = fitDistance(box);
    box.getCenter(controls.target);
    controls.cursor.copy(controls.target);
    controls.maxTargetRadius = box.getSize(new THREE.Vector3()).length() / 2; // so panning can't lose the model
    controls.minDistance = fit * 0.35;
    controls.maxDistance = fit * 2;
    camera.position.copy(homeDir).multiplyScalar(fit).add(controls.target);
  };

  const resize = () => {
    const w = host.clientWidth || 1;
    const h = host.clientHeight || 1;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    if (model) {
      // keep the learner's own angle and zoom
      const before = fit;
      fit = fitDistance(new THREE.Box3().setFromObject(model));
      controls.minDistance = fit * 0.35;
      controls.maxDistance = fit * 2;
      camera.position.sub(controls.target).multiplyScalar(fit / before).add(controls.target);
    }
    // Resizing clears the canvas, so draw in the same frame instead of flashing empty.
    cancelAnimationFrame(raf);
    draw();
  };

  /* clicking the model --------------------------------------------------- */
  const raycaster = new THREE.Raycaster();
  const firstHit = () => {
    if (!model) return undefined;
    return raycaster.intersectObject(model, true).find((hit) => hit.object instanceof THREE.Mesh);
  };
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

  const observer = new ResizeObserver(resize);
  observer.observe(host);

  const clear = () => {
    if (!model) return;
    scene.remove(model);
    disposeModel(model);
    model = null;
  };

  const setHome = (view?: View) => {
    homeDir = view ? VIEW_DIRS[view] : DEFAULT_DIR;
  };

  return {
    show(next, view) {
      clear();
      setHome(view);
      if (next) {
        dressModel(next);
        scene.add(next);
        model = next;
        frameModel();
      }
      requestDraw();
    },
    look(view) {
      setHome(view);
      frameModel();
      requestDraw();
    },
    project(at) {
      const point = new THREE.Vector3(...blenderToThree(at));
      const toPoint = point.clone().sub(camera.position);
      const distance = toPoint.length();
      raycaster.set(camera.position, toPoint.normalize());
      const hit = firstHit();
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
      clear();
      floor.dispose();
      environment.dispose();
      pmrem.dispose();
      renderer.dispose();
      // free the WebGL context now instead of waiting for garbage collection (browsers cap how many can be open)
      if (!renderer.getContext().isContextLost()) renderer.forceContextLoss();
      canvas.remove();
    },
  };
}

/** A lesson model to orbit and click, with a numbered button on each hotspot. */
export default function ModelView({ url, hotspots, selectedId, stepId, onSelect, label, numbers, className = "", view }: ModelViewProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const stage = useRef<Stage | null>(null);
  const dots = useRef(new Map<string, HTMLButtonElement>());
  const latest = useRef({ hotspots, onSelect, view, ready: false });
  /** goes up when the browser takes the WebGL context away, to build a new scene */
  const [attempt, setAttempt] = useState(0);
  const [noWebGL, setNoWebGL] = useState(false);
  /** goes up when the learner asks to load the model again */
  const [retry, setRetry] = useState(0);
  const [loaded, setLoaded] = useState<{ url: string; ok: boolean } | null>(null);

  const unsupported = noWebGL || attempt > MAX_RESTARTS;
  const status = unsupported ? "failed" : loaded?.url !== url ? "loading" : loaded.ok ? "ready" : "failed";

  const placeDots = () => {
    for (const h of latest.current.hotspots) {
      const dot = dots.current.get(h.id);
      if (!dot || !stage.current) continue;
      const { x, y, hidden } = stage.current.project(h.at);
      dot.style.transform = `translate(${x}px, ${y}px) translate(-50%, -50%)`;
      dot.toggleAttribute("data-behind", hidden);
    }
  };

  useLayoutEffect(() => {
    latest.current = { hotspots, onSelect, view, ready: status === "ready" };
    placeDots();
  });

  useEffect(() => {
    if (attempt > MAX_RESTARTS) return; // a device that keeps losing its context would loop for ever
    try {
      stage.current = createStage(hostRef.current!, {
        onPick: (point) => {
          const now = latest.current;
          // While a model loads, the old one is still on screen but the hotspots are the new one's.
          if (!now.ready) return;
          if (!point) return now.onSelect(null);
          const hit = nearestHotspot(point, now.hotspots, PICK_DISTANCE);
          if (hit) now.onSelect(hit.id);
        },
        onFrame: placeDots,
        onContextLost: () => setAttempt((n) => n + 1),
      });
    } catch (error) {
      console.error("Could not start the 3D viewer", error);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- only the browser can say whether WebGL works
      setNoWebGL(true);
    }
    return () => {
      stage.current?.dispose();
      stage.current = null;
    };
  }, [attempt]);

  // Every step starts from its own view, also when it shows the same model as the one before.
  // While another model loads, the old one stays as it is. The new one is shown from its own view.
  useEffect(() => {
    if (latest.current.ready) stage.current?.look(view);
  }, [view, stepId]);

  useEffect(() => {
    const target = stage.current;
    if (!target) return;
    let stale = false;
    new GLTFLoader()
      .loadAsync(url)
      .then((gltf) => {
        if (stale) return disposeModel(gltf.scene);
        target.show(gltf.scene, latest.current.view);
        setLoaded({ url, ok: true });
      })
      .catch((error) => {
        if (stale) return;
        console.error(`Could not show ${url}`, error);
        target.show(null);
        setLoaded({ url, ok: false });
      });
    return () => {
      stale = true;
    };
  }, [url, attempt, retry]);

  return (
    <div className={`flex ${className}`} data-failed={status === "failed" || undefined}>
      <div className="relative min-w-0 flex-1 overflow-clip">
        <div ref={hostRef} role="img" aria-label={label} hidden={status === "failed"} className="absolute inset-0 cursor-grab active:cursor-grabbing" />
        {status === "ready" &&
          hotspots.map((h, i) => {
            const selected = h.id === selectedId;
            const look = selected
              ? "size-9 bg-accent text-base text-black ring-2 ring-white"
              : stepId !== undefined && h.step === stepId
                ? "size-8 bg-fg text-sm text-bg ring-4 ring-accent group-hover:size-9"
                : "size-6 bg-fg text-xs text-bg ring-2 ring-black/50 group-hover:size-7";
            return (
              <button
                key={h.id}
                ref={(el) => {
                  if (el) dots.current.set(h.id, el);
                  else dots.current.delete(h.id);
                }}
                type="button"
                aria-label={h.label}
                aria-pressed={selected}
                onClick={() => onSelect(selected ? null : h.id)}
                className={`group absolute left-0 top-0 grid size-11 place-items-center rounded-full data-behind:opacity-35 ${selected ? "z-10" : ""}`}
              >
                <span
                  className={`grid place-items-center rounded-full font-bold tabular-nums shadow-[0_1px_6px_rgba(0,0,0,0.6)] transition-[width,height,background-color] duration-200 ${look}`}
                >
                  {numbers?.[h.id] ?? i + 1}
                </span>
              </button>
            );
          })}
        {status === "loading" && <p className="absolute inset-0 grid place-items-center text-sm text-muted">Loading the 3D model…</p>}
        {status === "failed" && (
          <div role="status" className="absolute inset-0 flex flex-col items-center justify-center px-6 pt-10 text-center text-sm text-muted">
            <p>{unsupported ? "This device can't show the 3D model." : "The 3D model could not be downloaded."}</p>
            {!unsupported && (
              <button
                type="button"
                onClick={() => {
                  setLoaded(null);
                  setRetry(retry + 1);
                }}
                className="min-h-11 text-fg underline underline-offset-4"
              >
                Try again
              </button>
            )}
          </div>
        )}
      </div>
      {/* beside the picture, so they never cover the model or its dots */}
      {status !== "failed" && (
        <div role="group" aria-label="Turn the model" className="grid shrink-0 divide-y divide-line border-l border-line bg-white/5 [@media(max-height:33rem)]:grid-cols-2">
          {VIEW_BUTTONS.map((b) => (
            <ViewButton key={b.view} label={b.label} onClick={() => stage.current?.look(b.view)} />
          ))}
          <ViewButton label="Reset" onClick={() => stage.current?.look(view)} />
        </div>
      )}
    </div>
  );
}

function ViewButton({ label, onClick }: { label: string; onClick(): void }) {
  return (
    <button type="button" onClick={onClick} className="grid min-h-11 w-13 place-items-center text-xs font-semibold hover:bg-white/10 focus-visible:-outline-offset-2!">
      <span>
        {label}
        <span className="sr-only"> view</span>
      </span>
    </button>
  );
}
