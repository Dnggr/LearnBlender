import * as THREE from "three";
import { LineMaterial } from "three/examples/jsm/lines/LineMaterial.js";
import { LineSegments2 } from "three/examples/jsm/lines/LineSegments2.js";
import { LineSegmentsGeometry } from "three/examples/jsm/lines/LineSegmentsGeometry.js";
import type { Edge, Positions } from "@/lib/build";

/** The colours, sizes and materials of the viewer, and how lines and points get into them. */

export const COLOR = {
  background: "#3d3d3d",
  grid: "#494949",
  axisX: "#8f3e47",
  axisY: "#5f8232",
  edge: "#17181c",
  select: "#ff9a2e",
  ghost: "#ffffff",
};
/** Line widths and point sizes, in CSS pixels. */
export const EDGE_WIDTH = 1.2;
export const SELECTED_EDGE_WIDTH = 1.6;
export const OUTLINE_WIDTH = 2.5;
const POINT_SIZE = 5;
/** Half the width of the floor grid and the space between its lines, in metres. */
const GRID_REACH = 8;
const GRID_STEP = 0.5;
/** Dash and gap of the ghost, in metres. */
export const GHOST_DASH = [0.04, 0.03];
export const WIRE_OPACITY = 0.12;

/**
 * What is drawn over what. The outline lies under the faces, which leave only the part of it outside
 * the model visible.
 */
export const ORDER = { grid: 0, axes: 1, outline: 2, faces: 3, edges: 4, ghost: 5, selectedEdges: 6, points: 7 };

/* The shaders write the colours of the design as they are, so there is no light or colour conversion in them. */
const SHARED_GLSL = /* glsl */ `
  const vec3 SELECT = vec3(255.0, 154.0, 46.0) / 255.0;
`;

/** Flat faces: #9ea0ac facing the light, #62636b facing away from it. The light sits up and to the left of the camera. */
export const faceMaterial = () =>
  new THREE.ShaderMaterial({
    uniforms: { opacity: { value: 1 } },
    // Moved back a little, so the edges on them stay clean.
    polygonOffset: true,
    polygonOffsetFactor: 1,
    polygonOffsetUnits: 1,
    vertexShader: /* glsl */ `
      attribute float selected;
      varying vec3 vNormal;
      varying float vSelected;
      void main() {
        vNormal = normalMatrix * normal;
        vSelected = selected;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      ${SHARED_GLSL}
      const vec3 LIGHT = vec3(-0.447, 0.745, 0.496);
      const vec3 GREY = vec3(158.0, 160.0, 172.0) / 255.0;
      uniform float opacity;
      varying vec3 vNormal;
      varying float vSelected;
      void main() {
        vec3 lit = GREY * min(1.0, 0.62 + 0.43 * max(0.0, dot(normalize(vNormal), LIGHT)));
        gl_FragColor = vec4(mix(lit, SELECT, 0.6 * vSelected), opacity);
      }`,
  });

/** Round points of one size on screen, drawn a little nearer than they are so the faces around them don't cut into them. */
export const pointMaterial = (pixelRatio: number) =>
  new THREE.ShaderMaterial({
    uniforms: { size: { value: POINT_SIZE * pixelRatio } },
    transparent: true,
    depthWrite: false,
    vertexShader: /* glsl */ `
      uniform float size;
      attribute float selected;
      varying float vSelected;
      void main() {
        vSelected = selected;
        gl_Position = projectionMatrix * vec4((modelViewMatrix * vec4(position, 1.0)).xyz * 0.995, 1.0);
        gl_PointSize = size;
      }`,
    fragmentShader: /* glsl */ `
      ${SHARED_GLSL}
      uniform float size;
      varying float vSelected;
      void main() {
        float inside = (0.5 - length(gl_PointCoord - 0.5)) * size;
        if (inside <= 0.0) discard;
        gl_FragColor = vec4(SELECT * vSelected, min(1.0, inside));
      }`,
  });

type LineOptions = ConstructorParameters<typeof LineMaterial>[0];

/** Lines whose width is in CSS pixels. LineSegments2 keeps their resolution in step with the canvas. */
export function lineSegments(color: string, linewidth: number, order: number, options: LineOptions = {}): LineSegments2 {
  const lines = new LineSegments2(new LineSegmentsGeometry(), new LineMaterial({ color, linewidth, ...options }));
  lines.renderOrder = order;
  lines.visible = false;
  return lines;
}

/** Replaces the lines. `points` holds x, y, z of both ends of each. */
export function setLines(lines: LineSegments2, points: number[]) {
  lines.geometry.dispose();
  lines.geometry = new LineSegmentsGeometry();
  lines.visible = points.length > 0;
  if (!lines.visible) return;
  lines.geometry.setPositions(points);
  if (lines.material.dashed) lines.computeLineDistances();
}

export const pointAt = (positions: Positions, vertex: number) => [0, 1, 2].map((axis) => positions[vertex * 3 + axis]);
/** x, y, z of both ends of every edge. */
export const endPoints = (edges: Edge[], positions: Positions) => edges.flatMap(([a, b]) => [...pointAt(positions, a), ...pointAt(positions, b)]);

/** Tells corners apart by where they are, because a folded part has its own vertices on top of others. */
export const cornerKey = (point: number[]) => point.map((value) => value.toFixed(4)).join();

/** Replaces what a mesh or a cloud of points is made of. */
export function setAttributes(object: THREE.Mesh | THREE.Points, attributes: Record<string, { values: number[]; size: number }>) {
  object.geometry.dispose();
  object.geometry = new THREE.BufferGeometry();
  for (const [name, { values, size }] of Object.entries(attributes)) {
    object.geometry.setAttribute(name, new THREE.Float32BufferAttribute(values, size));
  }
}

/** The floor: a grid with the X axis in red and the Y axis in green, in Blender coordinates. */
export function floorLines(): LineSegments2[] {
  const grid: number[] = [];
  for (let at = -GRID_REACH; at <= GRID_REACH; at += GRID_STEP) {
    if (at === 0) continue;
    grid.push(at, -GRID_REACH, 0, at, GRID_REACH, 0, -GRID_REACH, at, 0, GRID_REACH, at, 0);
  }
  const behind = { depthTest: false, depthWrite: false };
  const lines = [
    lineSegments(COLOR.grid, 1, ORDER.grid, behind),
    lineSegments(COLOR.axisX, 1.2, ORDER.axes, behind),
    lineSegments(COLOR.axisY, 1.2, ORDER.axes, behind),
  ];
  setLines(lines[0], grid);
  setLines(lines[1], [-GRID_REACH, 0, 0, GRID_REACH, 0, 0]);
  setLines(lines[2], [0, -GRID_REACH, 0, 0, GRID_REACH, 0]);
  return lines;
}
