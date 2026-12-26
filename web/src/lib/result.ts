import type { Check, LessonRow } from "./lessons";

/** What the result page needs of a lesson. The page gets this for all lessons, so it holds no steps. */
export interface ResultLesson extends LessonRow {
  checks: Pick<Check, "rule" | "name" | "label" | "hint">[];
}
type ResultCheck = ResultLesson["checks"][number];

/** What the Blender extension puts in a result link. See contract/result-link.vector.json. */
export interface ResultPayload {
  v: 1;
  lesson: string;
  passed: number;
  total: number;
  /** one 0 or 1 per lesson check, in lesson order */
  checks: number[];
  ext: string;
  blender: string;
  /** Unix seconds */
  at: number;
}

const isCount = (n: unknown): n is number => Number.isInteger(n) && (n as number) >= 0;

function isPayload(data: unknown): data is ResultPayload {
  if (!data || typeof data !== "object") return false;
  const p = data as Partial<Record<keyof ResultPayload, unknown>>;
  return (
    p.v === 1 &&
    typeof p.lesson === "string" &&
    isCount(p.passed) &&
    isCount(p.total) &&
    Array.isArray(p.checks) &&
    p.checks.every((c) => c === 0 || c === 1) &&
    typeof p.ext === "string" &&
    typeof p.blender === "string" &&
    isCount(p.at)
  );
}

/** Reads `v1.<base64url>`, with or without a leading `#`. Anything malformed is null. */
export function decodeResult(fragment: string): ResultPayload | null {
  const encoded = /^#?v1\.([\w-]+)$/.exec(fragment)?.[1];
  if (!encoded) return null;
  try {
    const binary = atob(encoded.replaceAll("-", "+").replaceAll("_", "/"));
    const bytes = Uint8Array.from(binary, (c) => c.charCodeAt(0));
    const data: unknown = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
    return isPayload(data) ? data : null;
  } catch {
    return null;
  }
}

export type Verdict =
  | { kind: "invalid" }
  | { kind: "unknown-lesson"; lessonId: string }
  | { kind: "outdated"; lesson: ResultLesson }
  | { kind: "failed"; lesson: ResultLesson; failed: ResultCheck[]; passed: number; total: number }
  | { kind: "passed"; lesson: ResultLesson; total: number };

/**
 * The advice for one failed check. Without the named object no other check on it could run, so only
 * the object_exists check gives advice then. The link does not carry the extension's own message.
 */
export function adviceFor(check: ResultCheck, failed: ResultCheck[]): string | undefined {
  const waiting = check.rule !== "object_exists" && failed.some((f) => f.rule === "object_exists" && f.name === check.name);
  return waiting ? `Not checked yet, because there is no object named ${check.name}.` : check.hint;
}

/** Decides from `checks` alone. The link's own `passed` and `total` are not trusted. */
export function judgeResult(payload: ResultPayload | null, lessons: ResultLesson[]): Verdict {
  if (!payload) return { kind: "invalid" };
  const lesson = lessons.find((l) => l.id === payload.lesson);
  if (!lesson) return { kind: "unknown-lesson", lessonId: payload.lesson };
  const total = lesson.checks.length;
  if (payload.checks.length !== total) return { kind: "outdated", lesson };
  const failed = lesson.checks.filter((_, i) => payload.checks[i] !== 1);
  if (failed.length > 0) return { kind: "failed", lesson, failed, passed: total - failed.length, total };
  return { kind: "passed", lesson, total };
}
