import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { getLesson } from "./lessons";
import { adviceFor, decodeResult, judgeResult, type ResultPayload } from "./result";

// Only web/ is guaranteed to be there when the site is deployed.
const contract = new URL("../../../contract/result-link.vector.json", import.meta.url);
const hasContract = existsSync(contract);
const vector = (hasContract ? JSON.parse(readFileSync(contract, "utf8")) : { payload: {}, fragment: "v1.e30" }) as {
  payload: ResultPayload;
  fragment: string;
};

const lesson = getLesson("2-03-extrude")!;
const base64url = (text: string) => `v1.${Buffer.from(text, "utf8").toString("base64url")}`;
const encode = (change: object) => base64url(JSON.stringify({ ...vector.payload, ...change }));

describe.skipIf(!hasContract)("decodeResult", () => {
  it("decodes the contract vector", () => {
    expect(decodeResult(vector.fragment)).toEqual(vector.payload);
  });

  it("encodes the payload to the same text as the extension does", () => {
    expect(encode({})).toBe(vector.fragment);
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
      { checks: [1, 1, 1, 1, 2] },
      { checks: [1, 1, 1, 1, true] },
      { checks: "11111" },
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

describe.skipIf(!hasContract)("judgeResult", () => {
  const judge = (change: Partial<ResultPayload>) => judgeResult({ ...vector.payload, ...change });

  it("judges null as invalid", () => {
    expect(judgeResult(null)).toEqual({ kind: "invalid" });
  });

  it("judges an unknown lesson", () => {
    expect(judge({ lesson: "9-99-nope" })).toEqual({ kind: "unknown-lesson", lessonId: "9-99-nope" });
  });

  it("judges a wrong check count as outdated", () => {
    for (const checks of [[], [1, 1, 1, 1], [1, 1, 1, 1, 1, 1]]) expect(judge({ checks })).toEqual({ kind: "outdated", lesson });
  });

  it("judges 1,1,1,0,1 as failed and returns the fourth check", () => {
    expect(judge({})).toEqual({ kind: "failed", lesson, failed: [lesson.checks[3]], passed: 4, total: 5 });
    expect(lesson.checks[3].rule).toBe("ground_contacts");
  });

  it("judges all ones as passed", () => {
    expect(judge({ checks: [1, 1, 1, 1, 1], passed: 5 })).toEqual({ kind: "passed", lesson, total: 5 });
  });

  it("does not trust passed/total when checks disagree", () => {
    expect(judge({ passed: 5, total: 5 })).toMatchObject({ kind: "failed", passed: 4, total: 5 });
    expect(judge({ passed: 0, total: 9, checks: [1, 1, 1, 1, 1] })).toMatchObject({ kind: "passed", total: 5 });
  });

  it("judges against the lessons it is given", () => {
    expect(judgeResult(vector.payload, [])).toMatchObject({ kind: "unknown-lesson" });
  });
});

describe("adviceFor", () => {
  const [exists, scale, ngons, contacts, backrest] = lesson.checks;

  it("gives every failed check of the real lesson its own hint", () => {
    for (const check of lesson.checks) expect(adviceFor(check, [check]), check.label).toBe(check.hint);
    expect(lesson.checks.every((check) => check.hint)).toBe(true);
  });

  it("gives only the rename hint when the object is missing", () => {
    const failed = [exists, scale, ngons, contacts, backrest];
    expect(adviceFor(exists, failed)).toContain("F2");
    for (const check of failed.slice(1)) expect(adviceFor(check, failed)).toBe("Not checked yet, because there is no object named Bench.");
  });

  it("keeps the hint of a check on another object", () => {
    const chair = { ...scale, name: "Chair" };
    expect(adviceFor(chair, [exists, chair])).toBe(chair.hint);
  });
});
