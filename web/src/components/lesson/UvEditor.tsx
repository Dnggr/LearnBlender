import { useEffect, useMemo, useRef } from "react";
import type { Build } from "@/lib/build";
import type { Lesson } from "@/lib/lessons";
import { imageLayers } from "@/lib/paint";
import { sampleTimeline, type Timeline } from "@/lib/timeline";
import { uvBounds, uvDrawing, uvInWords, type Place, type UvDrawing, type UvLook } from "@/lib/uv";
import { COLOR } from "../viewport/drawing";
import type { Player } from "../viewport/usePlayer";

/** Blender's own colors in the UV Editor, from the theme of 5.2.6. The orange is the one of the 3D view. */
const UV_COLOR = { back: "#303030", grid: "#424242", fine: "#363636", border: "#6c6c6c", line: "#c0c0c0", dimLine: "#8c8c8c", gray: "#707070", stretch: "#0000bc" };
/** How strong the fill of a face is. */
const FILL = { plain: 0.04, selected: 0.24, stretch: 0.9 };
/** Around the square, in pixels. Below it is room for the name of the editor. */
const [MARGIN, BELOW] = [20, 40];
/** How many squares the grid has each way, and how many small ones in all. */
const [GRID, FINE_GRID] = [8, 64];

/** The pictures of the build as elements that a canvas can draw, by name. Their rows go from the bottom up. */
function elementsOf(images: Build["images"]): Record<string, HTMLCanvasElement> {
  const layers = imageLayers(images);
  if (!layers) return {};
  const { size, data } = layers;
  const elements = Object.keys(images!).map((name, layer) => {
    const element = document.createElement("canvas");
    element.width = element.height = size;
    const context = element.getContext("2d")!;
    const pixels = context.createImageData(size, size);
    const start = layer * size * size * 4;
    for (let row = 0; row < size; row++) pixels.data.set(data.subarray(start + row * size * 4, start + (row + 1) * size * 4), (size - 1 - row) * size * 4);
    context.putImageData(pixels, 0, 0);
    return [name, element];
  });
  return Object.fromEntries(elements);
}

/** Draws the editor. `at` gives the place on the canvas of a U and V, in CSS pixels. */
function draw(context: CanvasRenderingContext2D, drawing: UvDrawing, at: (place: Place) => Place, pictures: Record<string, HTMLCanvasElement>) {
  const { canvas } = context;
  const { faces, lines, corners, shown, editing, dots, faceDots, stretch, images } = drawing;
  const [[left, bottom], [right, top]] = [at([0, 0]), at([1, 1])];
  context.globalAlpha = 1;
  context.fillStyle = UV_COLOR.back;
  context.fillRect(0, 0, canvas.width, canvas.height);

  const path = (points: Place[]) => {
    context.beginPath();
    points.map(at).forEach(([x, y], i) => (i === 0 ? context.moveTo(x, y) : context.lineTo(x, y)));
  };
  const grid = (count: number, color: string) => {
    context.strokeStyle = color;
    context.lineWidth = 1;
    for (let i = 1; i < count; i++) {
      for (const ends of [[[i / count, 0], [i / count, 1]], [[0, i / count], [1, i / count]]] as Place[][]) {
        path(ends);
        context.stroke();
      }
    }
  };
  // Small squares that would be too narrow to see are left out, as Blender does when you zoom out.
  if ((right - left) / FINE_GRID > 6) grid(FINE_GRID, UV_COLOR.fine);
  grid(GRID, UV_COLOR.grid);
  // The picture lies over the grid.
  for (const { name, amount } of images) {
    context.globalAlpha = amount;
    context.drawImage(pictures[name], left, top, right - left, bottom - top);
  }
  context.globalAlpha = 1;
  context.strokeStyle = UV_COLOR.border;
  context.strokeRect(left, top, right - left, bottom - top);

  for (const { places, amount } of faces) {
    path(places);
    context.closePath();
    const fill = (color: string, strength: number) => {
      context.globalAlpha = shown * strength;
      context.fillStyle = color;
      context.fill();
    };
    fill("#ffffff", FILL.plain * (1 - amount));
    fill(COLOR.select, FILL.selected * amount * (1 - stretch));
    fill(UV_COLOR.stretch, FILL.stretch * stretch);
  }
  const stroke = (ends: Place[], color: string | CanvasGradient, width: number, strength: number) => {
    path(ends);
    context.globalAlpha = shown * strength;
    context.strokeStyle = color;
    context.lineWidth = width;
    context.stroke();
  };
  context.lineCap = "round";
  for (const { ends } of lines) {
    stroke(ends, "#000", 3, editing);
    stroke(ends, UV_COLOR.gray, 1, 1 - editing);
  }
  // Selected lines come last, so that they lie over the others.
  const plain = dots > 0 ? UV_COLOR.line : UV_COLOR.dimLine;
  for (const { ends, amounts } of [...lines].sort((a, b) => Math.max(...a.amounts) - Math.max(...b.amounts))) {
    stroke(ends, plain, 1.2, editing);
    if (Math.max(...amounts) === 0) continue;
    const [[x1, y1], [x2, y2]] = ends.map(at);
    const fade = context.createLinearGradient(x1, y1, x2, y2);
    amounts.forEach((amount, end) => fade.addColorStop(end, `${COLOR.select}${Math.round(amount * 255).toString(16).padStart(2, "0")}`));
    stroke(ends, fade, 1.8, editing);
  }
  const dot = (place: Place, amount: number, strength: number) => {
    const [x, y] = at(place);
    for (const [color, part] of [["#000", 1], [COLOR.select, amount]] as const) {
      context.globalAlpha = shown * strength * part;
      context.fillStyle = color;
      context.beginPath();
      context.arc(x, y, 3, 0, 2 * Math.PI);
      context.fill();
    }
  };
  if (dots > 0) for (const { place, amount } of corners) dot(place, amount, dots);
  if (faceDots > 0) {
    for (const { places, amount } of faces) {
      const middle = [0, 1].map((axis) => places.reduce((sum, place) => sum + place[axis], 0) / places.length) as Place;
      dot(middle, amount, faceDots);
    }
  }
  context.globalAlpha = 1;
}

interface UvEditorProps {
  build: Build;
  lesson: Lesson;
  /** what it shows at rest; must be memoised, as for the 3D view */
  look: UvLook;
  /** the animation on the 3D view, which it goes along with */
  timeline: Timeline | null;
  player: Player;
  calm: boolean;
  /** An open part has nothing to do with it. It keeps its room, so the model keeps its size. */
  hidden: boolean;
}

/** The UV Editor of the UV Editing workspace, in the place where Blender has it: at the left of the 3D viewport. */
export default function UvEditor({ build, lesson, look, timeline, player, calm, hidden }: UvEditorProps) {
  const host = useRef<HTMLCanvasElement>(null);
  const bounds = useMemo(() => uvBounds(build, lesson), [build, lesson]);
  const pictures = useRef<{ build: Build; elements: Record<string, HTMLCanvasElement> } | null>(null);
  const playing = player.status === "done" ? null : timeline;
  const { subscribe } = player;

  useEffect(() => {
    const canvas = host.current!;
    const context = canvas.getContext("2d")!;
    if (pictures.current?.build !== build) {
      pictures.current = { build, elements: elementsOf(build.images) };
    }
    const { elements } = pictures.current;
    let drawing = uvDrawing(build, look);
    const show = () => {
      const { clientWidth: width, clientHeight: height } = canvas;
      const ratio = window.devicePixelRatio;
      const [wide, high] = [Math.round(width * ratio), Math.round(height * ratio)];
      if (canvas.width !== wide || canvas.height !== high) [canvas.width, canvas.height] = [wide, high];
      const size = bounds.max.map((value, axis) => value - bounds.min[axis]);
      const scale = Math.max(1, Math.min((width - 2 * MARGIN) / size[0], (height - MARGIN - BELOW) / size[1]));
      const [left, top] = [(width - size[0] * scale) / 2, MARGIN + (height - MARGIN - BELOW - size[1] * scale) / 2];
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      draw(context, drawing, ([u, v]) => [left + (u - bounds.min[0]) * scale, top + (bounds.max[1] - v) * scale], elements);
    };
    const observer = new ResizeObserver(show);
    observer.observe(canvas);
    const leave = playing && subscribe((seconds) => {
      const { index, progress } = sampleTimeline(playing, seconds);
      const { from, to } = playing.actions[index];
      drawing = uvDrawing(build, from, to, calm ? Math.round(progress) : progress);
      show();
    });
    if (!playing) show();
    return () => {
      observer.disconnect();
      leave?.();
    };
  }, [build, look, playing, subscribe, calm, bounds]);

  return (
    <div className={`relative min-w-0 flex-1 border-r-2 border-gap ${hidden ? "invisible" : ""}`}>
      <canvas ref={host} role="img" aria-label={uvInWords(build, look)} className="absolute inset-0 size-full" />
      <p className="pointer-events-none absolute bottom-2 left-4 text-sm text-fg">UV Editor</p>
    </div>
  );
}
