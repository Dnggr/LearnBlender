"use client";

import { useEffect, useState } from "react";
import type { Tick } from "@/lib/lessons";
import { loadTicks, saveTicks } from "@/lib/ticks";
import { Section } from "../LessonParts";
import { Icon } from "../ui";

/** What the learner must see in Unity. The extension can't look there, so they look and tick. The ticks stay in this browser. */
export default function TickList({ lessonId, entries }: { lessonId: string; entries: Tick[] }) {
  const [ticked, setTicked] = useState<string[]>([]);
  // After the first paint, because the server knows no ticks.
  useEffect(() => {
    const read = () => setTicked(loadTicks(lessonId));
    read();
    // The next tick here would take away what was ticked in another tab.
    window.addEventListener("storage", read);
    return () => window.removeEventListener("storage", read);
  }, [lessonId]);
  const toggle = (see: string) => {
    const next = ticked.includes(see) ? ticked.filter((other) => other !== see) : [...ticked, see];
    setTicked(next);
    saveTicks(lessonId, next);
  };
  return (
    <Section title="Look at it in Unity">
      <p className="mt-2 leading-relaxed text-muted">The extension can&apos;t see into Unity. Look for yourself, and tick what is true.</p>
      <ul className="mt-1 grid">
        {entries.map(({ see, fix }) => (
          <li key={see} className="mt-3 rounded-md bg-card p-4">
            <label className="flex min-h-11 cursor-pointer items-start gap-3 leading-relaxed">
              <input type="checkbox" checked={ticked.includes(see)} onChange={() => toggle(see)} className="mt-0.5 size-6 shrink-0 accent-accent" />
              {see}
            </label>
            <details className="ml-9 text-muted">
              <summary className="inline-flex min-h-11 cursor-pointer items-center text-accent-text underline underline-offset-4">Not so?</summary>
              <p className="pb-1 leading-relaxed">{fix}</p>
            </details>
          </li>
        ))}
      </ul>
      <div aria-live="polite">
        {entries.every(({ see }) => ticked.includes(see)) && (
          <p className="mt-4 inline-flex items-center gap-1.5 rounded-sm bg-good/15 px-3 py-1 text-sm font-semibold text-good">
            <Icon.Check width={16} height={16} aria-hidden />
            All ticked. It works in Unity.
          </p>
        )}
      </div>
    </Section>
  );
}
