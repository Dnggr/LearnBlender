import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { getLesson } from "./lessons";
import { decodeResult, judgeResult, type ResultPayload } from "./result";

const vector = JSON.parse(
  readFileSync(new URL("../../../contract/result-link.vector.json", import.meta.url), "utf8"),
) as { payload: ResultPayload; fragment: string };

const lesson = getLesson("2-03-extrude")!;
const base64url = (text: string) => `v1.${Buffer.from(text, "utf8").toString("base64url")}`;
const encode = (change: object) => base64url(JSON.stringify({ ...vector.payload, ...change }));

describe("decodeResult", () => {
  it("decodes the contract vector", () => {
    expect(decodeResult(vector.fragment)).toEqual(vector.payload);
  });

  it("decodes with a leading #", () => {
    expect(decodeResult(`#${vector.fragment}`)).toEqual(vector.payload);
  });

  it("decodes text outside ASCII as UTF-8", () => {
    expect(decodeResult(encode({ blender: "5.3.1 β ✓" }))?.blender).toBe("5.3.1 β ✓");
  });

  it.each([
    "",
    "#",
    "v1.",
    "v2.abc",
    "v1.!!!",
    "v1.e30",
    vector.fragment.slice(0, -10),
    vector.fragment.slice(0, -1),
    vector.fragment.replace("v1.", "v2."),
    base64url('{"v":1}'),
    base64url("[1,2]"),
    base64url("null"),
  ])("returns null for %s", (fragment) => {
    expect(decodeResult(fragment)).toBeNull();
  });

  it("rejects checks that are not all 0 or 1, and non-integer counts", () => {
    for (const change of [
      { checks: [1, 1, 1, 2] },
      { checks: [1, 1, 1, true] },
      { checks: "1111" },
      { passed: 3.5 },
      { passed: "3" },
      { passed: -1 },
      { total: 4.5 },
      { at: null },
    ]) {
      expect(decodeResult(encode(change)), JSON.stringify(change)).toBeNull();
    }
  });
});

describe("judgeResult", () => {
  const judge = (change: Partial<ResultPayload>) => judgeResult({ ...vector.payload, ...change });

  it("judges null as invalid", () => {
    expect(judgeResult(null)).toEqual({ kind: "invalid" });
  });

  it("judges an unknown lesson", () => {
    expect(judge({ lesson: "9-99-nope" })).toEqual({ kind: "unknown-lesson", lessonId: "9-99-nope" });
  });

  it("judges a wrong check count as outdated", () => {
    for (const checks of [[], [1, 1, 1], [1, 1, 1, 1, 1]]) expect(judge({ checks })).toEqual({ kind: "outdated", lesson });
  });

  it("judges 1,1,1,0 as failed and returns the fourth check", () => {
    expect(judge({})).toEqual({ kind: "failed", lesson, failed: [lesson.checks[3]], passed: 3, total: 4 });
  });

  it("judges all ones as passed", () => {
    expect(judge({ checks: [1, 1, 1, 1], passed: 4 })).toEqual({ kind: "passed", lesson, total: 4 });
  });

  it("does not trust passed/total when checks disagree", () => {
    expect(judge({ passed: 4, total: 4 })).toMatchObject({ kind: "failed", passed: 3, total: 4 });
    expect(judge({ passed: 0, total: 9, checks: [1, 1, 1, 1] })).toMatchObject({ kind: "passed", total: 4 });
  });

  it("judges against the lessons it is given", () => {
    expect(judgeResult(vector.payload, [])).toMatchObject({ kind: "unknown-lesson" });
  });
});
