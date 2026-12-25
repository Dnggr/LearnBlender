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
  /** a selected object that is not the active one: `object_selected` in Blender's theme */
  selectedObject: "#ed5700",
  ghost: "#ffffff",
};
/** Line widths and point sizes, in CSS pixels. */
export const EDGE_WIDTH = 1.2;
export const SELECTED_EDGE_WIDTH = 1.6;
export const OUTLINE_WIDTH = 2.5;
/** How much of an object's outline shows where something lies in front of it. Blender draws it fainter there too. */
const HIDDEN_OUTLINE = 0.35;
const ARROW_WIDTH = 3;
const POINT_SIZE = 5;
/** How much larger a selected point is in vertex select mode, so it stands out from the orange edges that end there. */
export const SELECTED_POINT_GROWTH = 0.6;
/** Half the width of the floor grid and the space between its lines, in metres. */
const GRID_REACH = 8;
const GRID_STEP = 0.5;
/** Dash and gap of the ghost, in metres. */
export const GHOST_DASH = [0.04, 0.03];

/**
 * What is drawn over what. The outline lies under the faces, which leave only the part of it outside
 * the model visible.
 */
export const ORDER = { grid: 0, axes: 1, outline: 2, faces: 3, edges: 4, objectOutline: 4.5, ghost: 5, arrows: 5, selectedEdges: 6, points: 7 };

/* The shaders write the colours of the design as they are, so there is no light or colour conversion in them. */
const SHARED_GLSL = /* glsl */ `
  const vec3 SELECT = vec3(255.0, 154.0, 46.0) / 255.0;
`;

/**
 * What a painted face adds to the shader. A paint is given for each corner twice, `A` and `B`, and `blend` goes from
 * one to the other: that is how the color changes between two shapes.
 *
 * The color is the paint's own in the same light as the grey, so a paint looks as flat as the rest of the model.
 * Two things are added, because they are what Metallic and Roughness teach. A metal shows a mirror image and no
 * color of its own, so it gets made-up surroundings to mirror: light above the horizon and dark below it. And
 * Roughness blurs what is mirrored: that horizon, and the spot of the light.
 */
const PAINT_GLSL = /* glsl */ `
  /* Blender keeps a color as amounts of light. This is what the screen needs. */
  vec3 onScreen(vec3 light) {
    return mix(12.92 * light, 1.055 * pow(max(light, 0.0), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, light));
  }

  vec3 painted(vec4 paint, vec2 finish, vec3 normal, vec3 toEye, float lit) {
    vec3 color = onScreen(paint.rgb);
    float metallic = paint.a;
    float roughness = finish.x;
    vec3 mirrored = reflect(-toEye, normal);
    // How far above the horizon the mirrored direction points. The world's up is Y.
    float up = (vec4(mirrored, 0.0) * viewMatrix).y;
    float blur = 0.03 + 1.6 * roughness * roughness;
    float sky = smoothstep(-blur, blur, up);
    float spot = pow(max(0.0, dot(mirrored, LIGHT)), mix(60.0, 2.0, sqrt(roughness))) * (1.0 - 0.75 * roughness);
    vec3 plain = color * lit + vec3(0.22 * spot);
    vec3 metal = color * (0.5 + 0.12 * up + 0.55 * sky + 0.9 * spot);
    return mix(plain, metal, metallic);
  }
`;

/**
 * Flat faces: #9ea0ac facing the light, #62636b facing away from it. The light sits up and to the left of the camera.
 * `painted` is for a build with paints: its faces have the color of their paint, or the same grey without one.
 */
export const faceMaterial = (painted = false) =>
  new THREE.ShaderMaterial({
    uniforms: { opacity: { value: 1 }, blend: { value: 0 } },
    defines: painted ? { PAINTED: "" } : {},
    // Moved back a little, so the edges on them stay clean.
    polygonOffset: true,
    polygonOffsetFactor: 1,
    polygonOffsetUnits: 1,
    vertexShader: /* glsl */ `
      attribute float selected;
      varying vec3 vNormal;
      varying float vSelected;
      #ifdef PAINTED
        attribute vec4 paintA;
        attribute vec2 finishA;
        attribute vec4 paintB;
        attribute vec2 finishB;
        varying vec4 vPaintA;
        varying vec2 vFinishA;
        varying vec4 vPaintB;
        varying vec2 vFinishB;
        varying vec3 vToEye;
      #endif
      void main() {
        vNormal = normalMatrix * normal;
        vSelected = selected;
        #ifdef PAINTED
          vPaintA = paintA;
          vFinishA = finishA;
          vPaintB = paintB;
          vFinishB = finishB;
          vToEye = -(modelViewMatrix * vec4(position, 1.0)).xyz;
        #endif
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      ${SHARED_GLSL}
      const vec3 LIGHT = vec3(-0.447, 0.745, 0.496);
      const vec3 GREY = vec3(158.0, 160.0, 172.0) / 255.0;
      uniform float opacity;
      varying vec3 vNormal;
      varying float vSelected;
      #ifdef PAINTED
        uniform float blend;
        varying vec4 vPaintA;
        varying vec2 vFinishA;
        varying vec4 vPaintB;
        varying vec2 vFinishB;
        varying vec3 vToEye;
        ${PAINT_GLSL}
      #endif
      void main() {
        vec3 lit = GREY * min(1.0, 0.62 + 0.43 * max(0.0, dot(normalize(vNormal), LIGHT)));
        #ifdef PAINTED
          float light = min(1.0, 0.62 + 0.43 * max(0.0, dot(normalize(vNormal), LIGHT)));
          vec3 from = vFinishA.y > 0.5 ? painted(vPaintA, vFinishA, normalize(vNormal), normalize(vToEye), light) : lit;
          vec3 to = vFinishB.y > 0.5 ? painted(vPaintB, vFinishB, normalize(vNormal), normalize(vToEye), light) : lit;
          lit = mix(from, to, blend);
        #endif
        gl_FragColor = vec4(mix(lit, SELECT, 0.6 * vSelected), opacity);
      }`,
  });

/** Round points of one size on screen, drawn a little nearer than they are so the faces around them don't cut into them. */
export const pointMaterial = (pixelRatio: number) =>
  new THREE.ShaderMaterial({
    uniforms: { size: { value: POINT_SIZE * pixelRatio }, growth: { value: 0 }, opacity: { value: 1 } },
    transparent: true,
    depthWrite: false,
    vertexShader: /* glsl */ `
      uniform float size;
      uniform float growth;
      attribute float selected;
      varying float vSelected;
      varying float vSize;
      void main() {
        vSelected = selected;
        vSize = size * (1.0 + growth * selected);
        gl_Position = projectionMatrix * vec4((modelViewMatrix * vec4(position, 1.0)).xyz * 0.995, 1.0);
        gl_PointSize = vSize;
      }`,
    fragmentShader: /* glsl */ `
      ${SHARED_GLSL}
      uniform float opacity;
      varying float vSelected;
      varying float vSize;
      void main() {
        float inside = (0.5 - length(gl_PointCoord - 0.5)) * vSize;
        if (inside <= 0.0) discard;
        gl_FragColor = vec4(SELECT * vSelected, min(1.0, inside) * opacity);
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

/** Three.js works these out again when it needs them. */
const forgetBounds = (geometry: THREE.BufferGeometry) => {
  geometry.boundingBox = null;
  geometry.boundingSphere = null;
};

/** Replaces the lines. `points` holds x, y, z of both ends of each. The same number of lines are moved in place. */
export function setLines(lines: LineSegments2, points: number[]) {
  lines.visible = points.length > 0;
  if (!lines.visible) return;
  // Both ends of a line are in one buffer.
  const buffer = (lines.geometry.getAttribute("instanceStart") as THREE.InterleavedBufferAttribute | undefined)?.data;
  if (buffer?.array.length === points.length) {
    buffer.set(points);
    buffer.needsUpdate = true;
    forgetBounds(lines.geometry);
  } else {
    lines.geometry.dispose();
    lines.geometry = new LineSegmentsGeometry();
    lines.geometry.setPositions(points);
  }
  if (lines.material.dashed) lines.computeLineDistances();
}

/**
 * The outline of one object among several. `mask` draws nothing: it marks every pixel the object covers, hidden or
 * not. The two lines lie on the object's rim and are only drawn outside those pixels: `line` where the rim is in
 * front, and `behind` fainter where something covers it. `number` is different for every object, from 0 to 254.
 *
 * All three are transparent, because only those are drawn in the order given: after everything solid, object by object.
 * The renderer needs a stencil buffer.
 */
export function objectOutline(number: number) {
  const order = ORDER.objectOutline + number / 1000;
  const marked = { transparent: true, depthWrite: false, stencilWrite: true, stencilRef: number + 1 };
  const outside = { ...marked, stencilFunc: THREE.NotEqualStencilFunc };
  const mask = new THREE.Mesh(
    new THREE.BufferGeometry(),
    new THREE.MeshBasicMaterial({ ...marked, colorWrite: false, depthTest: false, stencilZPass: THREE.ReplaceStencilOp }),
  );
  mask.renderOrder = order;
  mask.visible = false;
  const line = lineSegments(COLOR.select, 0, order + 0.0002, outside);
  // Marks what it draws, so that two lines that meet in a corner are not drawn over each other.
  const behind = lineSegments(COLOR.select, 0, order + 0.0004, { ...outside, opacity: HIDDEN_OUTLINE, depthFunc: THREE.GreaterDepth, stencilZPass: THREE.ReplaceStencilOp });
  behind.geometry = line.geometry;
  return { mask, line, behind };
}

export const pointAt = (positions: Positions, vertex: number) => [0, 1, 2].map((axis) => positions[vertex * 3 + axis]);
/** x, y, z of both ends of every edge. */
export const endPoints = (edges: Edge[], positions: Positions) => edges.flatMap(([a, b]) => [...pointAt(positions, a), ...pointAt(positions, b)]);

/** Replaces what a mesh or a cloud of points is made of. The same number of values are changed in place. */
export function setAttributes(object: THREE.Mesh | THREE.Points, attributes: Record<string, { values: number[]; size: number }>) {
  const all = Object.entries(attributes);
  if (all.some(([name, { values }]) => object.geometry.getAttribute(name)?.array.length !== values.length)) {
    object.geometry.dispose();
    object.geometry = new THREE.BufferGeometry();
    for (const [name, { values, size }] of all) object.geometry.setAttribute(name, new THREE.Float32BufferAttribute(values, size));
    return;
  }
  for (const [name, { values }] of all) {
    const attribute = object.geometry.getAttribute(name) as THREE.BufferAttribute;
    attribute.set(values);
    attribute.needsUpdate = true;
  }
  forgetBounds(object.geometry);
}

const ARROW_HEAD = { radius: 0.05, length: 0.15 };
const UP = new THREE.Vector3(0, 1, 0);

/** Arrows between points. `set` replaces them all. */
export function arrowGroup() {
  const group = new THREE.Group();
  const shafts = lineSegments(COLOR.select, ARROW_WIDTH, ORDER.arrows);
  const cone = new THREE.ConeGeometry(ARROW_HEAD.radius, ARROW_HEAD.length, 16);
  const material = new THREE.MeshBasicMaterial({ color: COLOR.select });
  const heads = new THREE.Group();
  group.add(shafts, heads);
  return {
    group,
    set(arrows: { from: [number, number, number]; to: [number, number, number] }[]) {
      heads.clear();
      const ends = arrows.flatMap((arrow) => {
        const to = new THREE.Vector3(...arrow.to);
        const along = to.clone().sub(new THREE.Vector3(...arrow.from)).normalize();
        const head = new THREE.Mesh(cone, material);
        head.renderOrder = ORDER.arrows;
        head.quaternion.setFromUnitVectors(UP, along);
        head.position.copy(to).addScaledVector(along, -ARROW_HEAD.length / 2);
        heads.add(head);
        return [...arrow.from, ...head.position.toArray()];
      });
      setLines(shafts, ends);
      group.updateMatrixWorld(true);
    },
    dispose() {
      cone.dispose();
      material.dispose();
    },
  };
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
