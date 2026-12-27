import { describe, expect, it } from "vitest";
import { LESSONS } from "./allLessons";
import type { NodePicture } from "./lessons";
import { boundsOf, dotAt, HEADER, NODE_WIDTH, nodeHeight, nodesInWords, PATH, ringAt, ROW, wireOffset } from "./nodes";

const picture: NodePicture = {
  nodes: [
    { name: "Color Ramp", at: [0, 10], rows: [{ name: "Color", side: "out", type: "color" }, { name: "Colors", stops: [[0, "#000000"], [1, "#FFFFFF"]], chosen: 0 }, { name: "Factor", side: "in", type: "value" }], more: true },
    { name: "Principled BSDF", at: [200, 0], rows: [{ name: "Base Color", side: "in", type: "color" }] },
    { name: "Noise Texture", at: [-200, 0], rows: [{ name: "Color", side: "out", type: "color" }] },
  ],
  wires: [["Color Ramp", "Color", "Principled BSDF", "Base Color"]],
};

describe("the picture of the nodes", () => {
  it("puts the dots of outputs on the right edge and those of inputs on the left, each in its row", () => {
    const out = dotAt(picture, "Color Ramp", "Color", "out");
    const into = dotAt(picture, "Color Ramp", "Factor", "in");
    expect([out.x, into.x]).toEqual([NODE_WIDTH, 0]);
    expect(out.y).toBeGreaterThan(10 + HEADER);
    expect(into.y).toBeGreaterThan(out.y + 40); // the strip and its fields are between them
    expect(into.y).toBeLessThan(10 + nodeHeight(picture.nodes[0]));
  });

  it("puts the ring around a title, a row, a field of the strip or a stop", () => {
    expect(ringAt(picture, ["Color Ramp"])).toMatchObject({ x: 2, y: 12 });
    const [pos, color] = [ringAt(picture, ["Color Ramp", "Pos"]), ringAt(picture, ["Color Ramp", "Stop color"])];
    expect(color.y).toBeGreaterThan(pos.y);
    const [first, last] = [ringAt(picture, ["Color Ramp", "Stop 0"]), ringAt(picture, ["Color Ramp", "Stop 1"])];
    expect(last.x - first.x).toBe(NODE_WIDTH - 16);
    expect(ringAt(picture, ["Principled BSDF", "Base Color"]).x).toBeLessThan(200);
  });

  it("says in words what is wired and what is not", () => {
    expect(nodesInWords(picture)).toBe("The nodes in the Shader Editor. Color of Color Ramp to Base Color of Principled BSDF. Noise Texture without a wire.");
    // The blue ring is a color, and nothing else says what to click.
    expect(nodesInWords({ ...picture, point: [["Color Ramp"], ["Principled BSDF", "Base Color"]] })).toMatch(/wire\. Color Ramp is used in this step\. Base Color of Principled BSDF.* is used in this step\.$/);
  });

  it("draws the Geometry Node Editor: a row with a dot on both sides, three numbers under one name, and wires that share an input", () => {
    const scatter: NodePicture = {
      path: ["Ground", "GeometryNodes", "Scatter stones"],
      nodes: [
        { name: "Group Input", at: [0, 0], rows: [{ name: "Geometry", side: "out", type: "geometry", shape: "bar" }] },
        { name: "Join Geometry", at: [400, 0], rows: [{ name: "Geometry", side: "both", type: "geometry", shape: "bar", many: true }] },
        { name: "Random Value.001", title: "Random Value", at: [200, 100], rows: [{ name: "Value", side: "out", type: "vector", field: true }, { name: "Max", side: "in", type: "vector", numbers: ["0.000", "0.000", "6.280"] }, { name: "Seed", side: "in", type: "integer" }] },
        { name: "Instance on Points", at: [200, 0], rows: [{ name: "Instances", side: "out", type: "geometry", shape: "bar" }] },
      ],
      wires: [["Group Input", "Geometry", "Join Geometry", "Geometry"], ["Instance on Points", "Instances", "Join Geometry", "Geometry"]],
    };
    const [into, out] = [dotAt(scatter, "Join Geometry", "Geometry", "in"), dotAt(scatter, "Join Geometry", "Geometry", "out")];
    expect([into.x, out.x, out.y]).toEqual([400, 400 + NODE_WIDTH, into.y]);
    expect([wireOffset(scatter, 0), wireOffset(scatter, 1)]).toEqual([-3, 3]);
    expect(ringAt(scatter, ["Random Value.001", "Max"]).height).toBe(4 * ROW);
    expect(dotAt(scatter, "Random Value.001", "Seed", "in").y - dotAt(scatter, "Random Value.001", "Max", "in").y).toBe(4 * ROW);
    expect(nodesInWords(scatter)).toMatch(/^The nodes in the Geometry Node Editor, in Ground > GeometryNodes > Scatter stones\. Geometry of Group Input to Geometry of Join Geometry\./);
    const lesson = { ...LESSONS[0], steps: [{ ...LESSONS[0].steps[0], nodes: scatter }] };
    expect(boundsOf(lesson)!.y).toBeLessThan(-PATH);
  });

  it("has the same size in every step of a lesson, with every node and ring inside", () => {
    const drawn = LESSONS.filter((lesson) => lesson.steps.some((step) => step.nodes));
    expect(drawn.length).toBeGreaterThan(0);
    for (const lesson of LESSONS) {
      const bounds = boundsOf(lesson);
      expect(bounds !== null).toBe(drawn.includes(lesson));
      for (const { id, nodes } of lesson.steps) {
        for (const box of [...(nodes?.nodes.map((node) => ({ x: node.at[0], y: node.at[1], width: NODE_WIDTH, height: nodeHeight(node) })) ?? []), ...(nodes?.point?.map((what) => ringAt(nodes, what)) ?? [])]) {
          expect(box.x, `${lesson.id} ${id}`).toBeGreaterThan(bounds!.x);
          expect(box.y).toBeGreaterThan(bounds!.y);
          expect(box.x + box.width).toBeLessThan(bounds!.x + bounds!.width);
          expect(box.y + box.height).toBeLessThan(bounds!.y + bounds!.height);
        }
      }
    }
  });

  it("never lays one node over another", () => {
    for (const lesson of LESSONS)
      for (const { id, nodes } of lesson.steps)
        nodes?.nodes.forEach((a, i) =>
          nodes.nodes.slice(i + 1).forEach((b) => {
            const apart = Math.abs(a.at[0] - b.at[0]) >= NODE_WIDTH || a.at[1] + nodeHeight(a) <= b.at[1] || b.at[1] + nodeHeight(b) <= a.at[1];
            expect(apart, `${lesson.id} ${id}: ${a.name} and ${b.name}`).toBe(true);
          }),
        );
  });
});
