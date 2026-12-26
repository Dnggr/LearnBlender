"use client";

import { useRef, useState } from "react";
import { makeBackup, restoreBackup, type Restored } from "@/lib/backup";
import { countPassed } from "@/lib/course";
import type { LessonRow } from "@/lib/lessons";
import { Section } from "./LessonParts";

const TROUBLE: Record<Extract<Restored, { ok: false }>["why"], string> = {
  "not a backup": "This is not a progress file from Blearn. Its name begins with blearn-progress.",
  newer: "This file comes from a newer version of Blearn. Load this page again, then try once more.",
  blocked: "Your browser blocked saving. Allow this site to store data, then try once more.",
};

/** Saves the progress of this browser to a file, and adds such a file to it. `lessons` are those to count. */
export default function BackupPanel({ lessons }: { lessons: LessonRow[] }) {
  const input = useRef<HTMLInputElement>(null);
  const [message, setMessage] = useState<{ text: string; bad?: boolean } | null>(null);

  const save = () => {
    const url = URL.createObjectURL(new Blob([makeBackup()], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `blearn-progress-${new Date().toISOString().slice(0, 10)}.json`;
    link.click();
    URL.revokeObjectURL(url);
    setMessage({ text: "The file is in your downloads." });
  };

  const load = async (file: File) => {
    const result = restoreBackup(await file.text());
    if (!result.ok) return setMessage({ text: TROUBLE[result.why], bad: true });
    // Tells the lists on this page to read again, as they do when another tab saves something.
    window.dispatchEvent(new StorageEvent("storage"));
    // A file from another version can name lessons that are not on this site.
    const count = countPassed(lessons, result.passed);
    setMessage({ text: `Done. This browser now has ${count} passed ${count === 1 ? "lesson" : "lessons"}.` });
  };

  return (
    <div className="mt-12">
      <Section title="Keep your progress">
        <p className="mt-2 leading-relaxed text-muted">Your progress is only in this browser, and it is gone when you clear the browser&apos;s data. Save it to a file to keep it, or to go on with another browser or PC. Loading a file adds to what is here and removes nothing.</p>
        <div className="mt-4 flex flex-wrap gap-3">
          <button type="button" onClick={save} className="btn btn-ghost min-h-11 px-5">
            Save progress to a file
          </button>
          <button type="button" onClick={() => input.current?.click()} className="btn btn-ghost min-h-11 px-5">
            Load progress from a file
          </button>
          <input
            ref={input}
            type="file"
            accept=".json,application/json"
            hidden
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = ""; // so that the same file can be chosen again
              if (file) void load(file);
            }}
          />
        </div>
        <p role="status" className={`mt-3 min-h-6 ${message?.bad ? "font-semibold" : "text-muted"}`}>
          {message?.text}
        </p>
      </Section>
    </div>
  );
}
