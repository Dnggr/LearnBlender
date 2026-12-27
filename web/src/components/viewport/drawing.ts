import * as THREE from "three";
import { LineMaterial } from "three/examples/jsm/lines/LineMaterial.js";
import { LineSegments2 } from "three/examples/jsm/lines/LineSegments2.js";
import { LineSegmentsGeometry } from "three/examples/jsm/lines/LineSegmentsGeometry.js";
import type { Build, Edge, Positions } from "@/lib/build";
import { imageLayers } from "../../lib/paint";
import { LENS } from "./lens";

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
  /** a selected bone in Pose Mode: `bone_pose` in Blender's theme */
  pose: "#50c8ff",
  /** an edge that is marked as a seam: `seam` in Blender's theme */
  seam: "#db2512",
  ghost: "#ffffff",
};
/** Line widths and point sizes, in CSS pixels. */
export const EDGE_WIDTH = 1.2;
export const SELECTED_EDGE_WIDTH = 1.6;
/** Wider than a selected edge, so the red shows on both sides of one, as in Blender. */
export const SEAM_WIDTH = 5;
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
export const ORDER = { grid: 0, axes: 1, outline: 2, faces: 3, edges: 4, seams: 4.2, objectOutline: 4.5, ghost: 5, arrows: 5, selectedEdges: 6, points: 7 };

/* The shaders write the colours of the design as they are, so there is no light or colour conversion in them. */
const SHARED_GLSL = /* glsl */ `
  const vec3 SELECT = vec3(255.0, 154.0, 46.0) / 255.0;
`;

/**
 * Blender's Noise Texture and Wave Texture, as its own shaders work them out (`gpu_shader_common_hash.glsl`,
 * `gpu_shader_material_noise.glsl` and `gpu_shader_material_tex_wave.glsl`), with the settings of a new node:
 * 3D, fBM, Detail 2, Roughness 0.5, Lacunarity 2. So a patch is in the same place as in Blender: on a flat square,
 * these formulas gave the values of a render in 5.2.6 to within 0.001.
 */
const PATTERN_GLSL = /* glsl */ `
  uint turned(uint x, int k) {
    return (x << k) | (x >> (32 - k));
  }

  uint hashOf(ivec3 cell) {
    uint a = 0xdeadbeefu + 12u + 13u;
    uint b = a + uint(cell.y);
    uint c = a + uint(cell.z);
    a += uint(cell.x);
    c ^= b; c -= turned(b, 14);
    a ^= c; a -= turned(c, 11);
    b ^= a; b -= turned(a, 25);
    c ^= b; c -= turned(b, 16);
    a ^= c; a -= turned(c, 4);
    b ^= a; b -= turned(a, 14);
    c ^= b; c -= turned(b, 24);
    return c;
  }

  float slope(ivec3 cell, vec3 f) {
    uint h = hashOf(cell) & 15u;
    float u = h < 8u ? f.x : f.y;
    float v = h < 4u ? f.y : (h == 12u || h == 14u) ? f.x : f.z;
    return ((h & 1u) != 0u ? -u : u) + ((h & 2u) != 0u ? -v : v);
  }

  /* Perlin noise, from -1 to 1. */
  float perlin(vec3 p) {
    vec3 low = floor(p);
    ivec3 cell = ivec3(low);
    vec3 f = p - low;
    vec3 t = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float bottom = mix(
      mix(slope(cell, f), slope(cell + ivec3(1, 0, 0), f - vec3(1.0, 0.0, 0.0)), t.x),
      mix(slope(cell + ivec3(0, 1, 0), f - vec3(0.0, 1.0, 0.0)), slope(cell + ivec3(1, 1, 0), f - vec3(1.0, 1.0, 0.0)), t.x),
      t.y);
    float top = mix(
      mix(slope(cell + ivec3(0, 0, 1), f - vec3(0.0, 0.0, 1.0)), slope(cell + ivec3(1, 0, 1), f - vec3(1.0, 0.0, 1.0)), t.x),
      mix(slope(cell + ivec3(0, 1, 1), f - vec3(0.0, 1.0, 1.0)), slope(cell + ivec3(1, 1, 1), f - vec3(1.0, 1.0, 1.0)), t.x),
      t.y);
    return 0.982 * mix(bottom, top, t.z);
  }

  /*
   * Three layers of it, each twice as fine and half as strong, from 0 to 1. With 3 channels it is the Color of a Noise
   * Texture: the clouds from three different places. It is one loop, because a graphics card copies a function to
   * every place that calls it, and with some hundred copies the page stood still for seconds until they were compiled.
   */
  vec3 clouds(vec3 p, int channels) {
    vec3 sum = vec3(0.0);
    for (int i = 0; i < 9; i++) {
      int channel = i / 3;
      if (channel >= channels) break;
      vec3 from = channel == 0 ? p : channel == 1 ? p + vec3(165.445278, 162.768214, 193.408404) : p + vec3(155.580915, 177.154631, 138.140035);
      float fine = float(1 << (i - 3 * channel));
      sum[channel] += perlin(fine * from) / fine;
    }
    return 0.5 * sum / 1.75 + 0.5;
  }

  /* A Noise Texture, its brightness for a Color Ramp, or a Wave Texture with bands of the Sine profile along an axis. */
  vec3 patternAt(float kind, vec3 p, float distortion, float axis) {
    bool isWave = kind > 3.5;
    if (isWave) p = (p + 0.000001) * 0.999999;
    vec3 noise = clouds(p, isWave ? (distortion != 0.0 ? 1 : 0) : 3);
    if (kind < 2.5) return noise;
    if (!isWave) return vec3(dot(noise, vec3(0.2126, 0.7152, 0.0722)));
    float n = 20.0 * (axis < 0.5 ? p.x : axis < 1.5 ? p.y : p.z) + distortion * (noise.x * 2.0 - 1.0);
    return vec3(0.5 + 0.5 * sin(n - 1.5707963));
  }
`;

/**
 * What a painted face adds to the shader. A paint is given for each corner twice, `A` and `B`, and `blend` goes from
 * one to the other: that is how the look changes between two shapes. `paintNumbers` in lib/paint.ts says what the
 * numbers of a paint are.
 *
 * The color is the paint's own in the same light as the gray, so a paint looks as flat as the rest of the model.
 * Two things are added, because they are what Metallic and Roughness teach. A metal shows a mirror image and no
 * color of its own, so it gets made-up surroundings to mirror: light above the horizon and dark below it. And
 * Roughness blurs what is mirrored: that horizon, and the spot of the light.
 *
 * A normal map turns the direction that a point faces, and with it everything above. The shape stays as it is.
 */
const PAINT_GLSL = /* glsl */ `
  #ifdef PATTERNS
    ${PATTERN_GLSL}
  #endif
  #ifdef PICTURES
    uniform sampler2DArray pictures;
  #endif

  /* Blender keeps a color as amounts of light. This is what the screen needs. */
  vec3 onScreen(vec3 light) {
    return mix(12.92 * light, 1.055 * pow(max(light, 0.0), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, light));
  }

  /* Base Color at a place on the face. A Color Ramp takes the brightness of a color that is wired to its Factor. */
  vec3 baseColor(vec4 first, vec4 second, vec4 pattern, vec2 bands, vec3 place) {
    float kind = pattern.x;
    if (kind < 1.5) return first.rgb;
    #ifdef PICTURES
      // The texture gives amounts of light, and starts again outside the square, as an Image Texture does.
      if (kind > 4.5) return texture(pictures, vec3(place.xy, floor(pattern.y + 0.5))).rgb;
    #endif
    #ifdef PATTERNS
      vec3 value = patternAt(kind, place * pattern.y, bands.x, bands.y);
      if (kind < 2.5) return value;
      return mix(first.rgb, second.rgb, clamp((value.x - pattern.z) / max(pattern.w - pattern.z, 0.00001), 0.0, 1.0));
    #else
      return first.rgb;
    #endif
  }

  #ifdef PICTURES
    /*
     * The direction that a normal map gives a point: red leans along U, green along V and blue points straight out.
     * How the place on the picture and the place in space change from pixel to pixel says where U and V run on the model.
     */
    vec3 tilted(float layer, vec2 uv, vec3 normal, vec3 at) {
      vec3 dx = dFdx(at), dy = dFdy(at);
      vec2 across = dFdx(uv), up = dFdy(uv);
      vec3 one = cross(dy, normal), two = cross(normal, dx);
      vec3 alongU = one * across.x + two * up.x;
      vec3 alongV = one * across.y + two * up.y;
      float most = max(dot(alongU, alongU), dot(alongV, alongV));
      // The picture is stored as light. The numbers of a direction are the bytes as they are.
      vec3 lean = onScreen(texture(pictures, vec3(uv, layer)).rgb) * 2.0 - 1.0;
      if (most == 0.0) return normal;
      return normalize((alongU * lean.x + alongV * lean.y) / sqrt(most) + normal * lean.z);
    }
  #endif

  vec3 painted(vec4 first, vec4 second, vec4 pattern, vec2 bands, vec3 place, vec3 normal, vec3 toEye, vec3 at) {
    #ifdef PICTURES
      if ((pattern.x < 1.5 || pattern.x > 4.5) && bands.y > 0.5) normal = tilted(floor(bands.y - 0.5), place.xy, normal, at);
    #endif
    float lit = lightOn(normal);
    vec3 color = onScreen(baseColor(first, second, pattern, bands, place));
    float metallic = first.a;
    float roughness = second.a;
    vec3 mirrored = reflect(-toEye, normal);
    // How far above the horizon the mirrored direction points. The world's up is Y.
    float up = (vec4(mirrored, 0.0) * viewMatrix).y;
    float blur = 0.03 + 1.6 * roughness * roughness;
    float sky = smoothstep(-blur, blur, up);
    float spot = pow(max(0.0, dot(mirrored, LIGHT)), mix(60.0, 2.0, sqrt(roughness))) * (1.0 - 0.75 * roughness);
    vec3 plain = color * lit + vec3(0.22 * spot);
    vec3 metal = color * (0.4 + 0.1 * up + 0.5 * sky + 0.8 * spot);
    return mix(plain, metal, metallic);
  }
`;

/** The names of what `PAINT_GLSL` takes for each corner, and how many numbers each has. `A` or `B` follows the name. */
export const PAINT_PARTS = [["first", 4], ["second", 4], ["pattern", 4], ["bands", 2], ["place", 3]] as const;
const eachPart = (write: (name: string, type: string) => string) =>
  ["A", "B"].flatMap((side) => PAINT_PARTS.map(([name, size]) => write(name + side, `vec${size}`))).join("\n        ");
const capital = (name: string) => name[0].toUpperCase() + name.slice(1);
const paintOf = (side: string) => `painted(${PAINT_PARTS.map(([name]) => `v${capital(name)}${side}`).join(", ")}, normalize(vNormal), normalize(vToEye), -vToEye)`;

/**
 * Flat faces: #9ea0ac facing the light, #62636b facing away from it. The light sits up and to the left of the camera.
 * `painted` is for a build with paints: its faces have the look of their paint, or the same gray without one.
 * `pictures` holds the images of those paints, and is freed with the material. `patterns` is for a build with a noise or
 * a wave: they take a graphics card long to compile, so the others go without.
 */
export const faceMaterial = (painted = false, pictures: THREE.DataArrayTexture | null = null, patterns = false) => {
  const material = new THREE.ShaderMaterial({
    uniforms: { opacity: { value: 1 }, blend: { value: 0 }, mark: { value: 0 }, pick: { value: new THREE.Color().setStyle(COLOR.select, THREE.LinearSRGBColorSpace) }, weighted: { value: 0 }, ...(pictures && { pictures: { value: pictures } }) },
    defines: { ...(painted && { PAINTED: "" }), ...(pictures && { PICTURES: "" }), ...(patterns && { PATTERNS: "" }) },
    // Moved back a little, so the edges on them stay clean.
    polygonOffset: true,
    polygonOffsetFactor: 1,
    polygonOffsetUnits: 1,
    vertexShader: /* glsl */ `
      attribute float selected;
      attribute float weight;
      attribute float inward;
      varying float vWeight;
      varying float vNone;
      varying float vInward;
      varying vec3 vNormal;
      varying float vSelected;
      #ifdef PAINTED
        ${eachPart((name, type) => `attribute ${type} ${name};`)}
        ${eachPart((name, type) => `varying ${type} v${capital(name)};`)}
        varying vec3 vToEye;
      #endif
      void main() {
        vNormal = normalMatrix * normal;
        vSelected = selected;
        vWeight = weight;
        vNone = weight == 0.0 ? 1.0 : 0.0;
        vInward = inward;
        #ifdef PAINTED
        ${eachPart((name) => `v${capital(name)} = ${name};`)}
          vToEye = -(modelViewMatrix * vec4(position, 1.0)).xyz;
        #endif
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      ${pictures ? "precision highp sampler2DArray;" : ""}
      const vec3 LIGHT = vec3(-0.447, 0.745, 0.496);
      const vec3 GRAY = vec3(158.0, 160.0, 172.0) / 255.0;
      const float MARK_LIGHT = 1.5;
      const float MARK_WHITE = 0.25;
      /* How much light a point gets that faces this way. */
      float lightOn(vec3 normal) {
        return min(1.0, 0.62 + 0.43 * max(0.0, dot(normal, LIGHT)));
      }
      uniform float opacity;
      uniform float mark;
      uniform vec3 pick;
      uniform float weighted;
      varying float vWeight;
      varying float vNone;
      varying float vInward;
      varying vec3 vNormal;
      varying float vSelected;
      #ifdef PAINTED
        uniform float blend;
        ${eachPart((name, type) => `varying ${type} v${capital(name)};`)}
        varying vec3 vToEye;
        ${PAINT_GLSL}
      #endif
      /* Blender's colors in Weight Paint: blue for a little, then green and yellow, and red for 1. A point without any weight is black. */
      vec3 heat(float w, float none) {
        float strong = 0.5 + 0.5 * w;
        return mix(strong * clamp(vec3(4.0 * w - 2.0, w < 0.5 ? 4.0 * w : 4.0 - 4.0 * w, 2.0 - 4.0 * w), 0.0, 1.0), vec3(0.08), none);
      }
      void main() {
        // Only a part that folds shows the back of a face, see model.ts.
        vec3 lit = GRAY * lightOn(normalize(gl_FrontFacing ? vNormal : -vNormal));
        #ifdef PAINTED
          vec3 gray = lit;
          // A pattern is some work, so the side that does not show is left out.
          if (blend < 1.0) lit = vPatternA.x > 0.5 ? ${paintOf("A")} : gray;
          if (blend > 0.0) lit = mix(lit, vPatternB.x > 0.5 ? ${paintOf("B")} : gray, blend);
        #endif
        if (weighted > 0.0 && vWeight >= 0.0) lit = mix(lit, heat(vWeight, vNone) * min(1.0, 0.72 + 0.33 * max(0.0, dot(normalize(vNormal), LIGHT))), weighted);
        // Face Orientation lays this red over the backs of faces: face_back in the theme of Blender.
        lit = mix(lit, vec3(1.0, 0.0, 0.0), 0.702 * vInward);
        // With mark, the faces that stand out are lighter and not orange: see marksParts in lib/objects.ts.
        // First more of the same color, then a little white. With white alone, red turns pink.
        float most = max(max(lit.r, lit.g), max(lit.b, 0.001));
        vec3 lighter = mix(lit * min(MARK_LIGHT, 1.0 / most), vec3(1.0), MARK_WHITE);
        gl_FragColor = vec4(mix(lit, mix(mix(lit, pick, 0.6), lighter, mark), vSelected), opacity);
      }`,
  });
  if (pictures) material.addEventListener("dispose", () => pictures.dispose());
  return material;
};

/** The pictures of a build as the shader takes them, or null without any. */
export function pictureTexture(images: Build["images"]): THREE.DataArrayTexture | null {
  const layers = imageLayers(images);
  if (!layers) return null;
  const texture = new THREE.DataArrayTexture(layers.data, layers.size, layers.size, layers.count);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.magFilter = THREE.LinearFilter;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.generateMipmaps = true;
  texture.anisotropy = 4;
  texture.needsUpdate = true;
  return texture;
}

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
        // 0.5% of the distance. A long lens stands further away, and its first number there is that much larger.
        float nearer = 0.005 * ${(1 / Math.tan((LENS * Math.PI) / 360)).toFixed(4)} / projectionMatrix[1][1];
        gl_Position = projectionMatrix * vec4((modelViewMatrix * vec4(position, 1.0)).xyz * (1.0 - nearer), 1.0);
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

/**
 * A shape without any points yet, that names what it will have. Three.js compiles another shader for a shape with normals
 * than for one without, so with a plain empty one, what the stage compiles ahead would be the wrong one.
 */
export const emptyGeometry = (...names: ("position" | "normal")[]) => {
  const geometry = new THREE.BufferGeometry();
  for (const name of names) geometry.setAttribute(name, new THREE.Float32BufferAttribute([], 3));
  return geometry;
};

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
 * front, and `behind` fainter where something covers it. `first + number` is different for every object, from 0 to 254.
 *
 * All three are transparent, because only those are drawn in the order given: after everything solid, object by object.
 * The renderer needs a stencil buffer.
 */
export function objectOutline(number: number, first = 0) {
  const order = ORDER.objectOutline + number / 1000;
  const marked = { transparent: true, depthWrite: false, stencilWrite: true, stencilRef: first + number + 1 };
  const outside = { ...marked, stencilFunc: THREE.NotEqualStencilFunc };
  const mask = new THREE.Mesh(
    emptyGeometry("position"),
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
export function setAttributes(object: THREE.Mesh | THREE.Points, attributes: Record<string, { values: ArrayLike<number>; size: number }>) {
  const all = Object.entries(attributes);
  if (all.some(([name, { values }]) => object.geometry.getAttribute(name)?.array.length !== values.length)) {
    object.geometry.dispose();
    object.geometry = new THREE.BufferGeometry();
    for (const [name, { values, size }] of all) object.geometry.setAttribute(name, new THREE.Float32BufferAttribute(Array.isArray(values) ? values : new Float32Array(values), size));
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
  // Never drawn: with it, the shader of the heads is compiled ahead with all others.
  const first = new THREE.Mesh(cone, material);
  first.visible = false;
  group.add(shafts, heads, first);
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
