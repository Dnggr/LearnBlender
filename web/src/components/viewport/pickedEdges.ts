import * as THREE from "three";
import type { LineSegments2 } from "three/examples/jsm/lines/LineSegments2.js";
import { LineSegmentsGeometry } from "three/examples/jsm/lines/LineSegmentsGeometry.js";
import type { EdgeSides, Positions } from "@/lib/build";
import type { SelectMode } from "@/lib/frames";
import { COLOR, lineSegments, ORDER, pointAt, SELECTED_EDGE_WIDTH } from "./drawing";

/** The selected edges of a look that has a select mode. Each end has its own colour, for the fade of vertex mode. */

/** In CSS pixels. Wider than the wire, because in edge mode there is nothing else to show the selection. */
const WIDTH: Record<SelectMode, number> = { vertex: 1.8, edge: 3, face: SELECTED_EDGE_WIDTH };
export const pickedWidth = (selectMode: SelectMode | undefined) => WIDTH[selectMode ?? "face"];

/** How much an edge is selected before it is drawn, as for the edges of a look without a select mode. Below it the line would be dark. */
const MIN_AMOUNT = 0.5;

const WIRE = new THREE.Color(COLOR.edge);
const SELECTED = new THREE.Color(COLOR.select);

export function pickedEdgeLines(): LineSegments2 {
  // The colours are in the vertices. The dark edges are in the same place, so these are moved forward a little.
  const lines = lineSegments("white", WIDTH.edge, ORDER.selectedEdges, {
    vertexColors: true,
    polygonOffset: true,
    polygonOffsetFactor: -1,
    polygonOffsetUnits: -2,
  });
  lines.frustumCulled = false; // the buffers have room for more edges than are drawn, so their bounds mean nothing
  return lines;
}

/** Draws the sides that are selected at one end or both. The buffers have room for every side, and are changed in place. */
export function setPickedEdges(lines: LineSegments2, sides: EdgeSides[], ends: [number, number][], positions: Positions, width: number) {
  const picked = sides.flatMap(({ edge }, i) => (Math.max(...ends[i]) >= MIN_AMOUNT ? [{ edge, amounts: ends[i] }] : []));
  lines.visible = picked.length > 0;
  if (!lines.visible) return;
  lines.material.linewidth = width;
  const size = sides.length * 6;
  // Both ends of a line are in one buffer.
  const bufferOf = (name: string) => (lines.geometry.getAttribute(name) as THREE.InterleavedBufferAttribute | undefined)?.data;
  if (bufferOf("instanceStart")?.array.length !== size) {
    lines.geometry.dispose();
    lines.geometry = new LineSegmentsGeometry().setPositions(new Float32Array(size)).setColors(new Float32Array(size));
  }
  const color = new THREE.Color();
  for (const [name, values] of [
    ["instanceStart", picked.flatMap(({ edge }) => edge.flatMap((vertex) => pointAt(positions, vertex)))],
    ["instanceColorStart", picked.flatMap(({ amounts }) => amounts.flatMap((amount) => color.lerpColors(WIRE, SELECTED, amount).toArray()))],
  ] as const) {
    const buffer = bufferOf(name)!;
    buffer.set(values);
    buffer.needsUpdate = true;
  }
  lines.geometry.instanceCount = picked.length;
}
