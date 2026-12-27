"use client";

import Link from "next/link";
import { useState } from "react";
import { findModifiers, manualLink, type ModifierRow } from "@/lib/modifierList";
import SearchField from "./SearchField";

type Lessons = Record<string, { id: string; title: string }>;

const LINK = "grid min-h-8 place-items-center rounded-sm px-2 text-sm underline-offset-4 hover:underline";

function WhereTo({ row, lessons }: { row: ModifierRow; lessons: Lessons }) {
  if (row.lesson)
    return (
      <Link href={`/learn/${lessons[row.lesson].id}`} title={lessons[row.lesson].title} className={`${LINK} text-accent-text`}>
        <span>
          <span className="sr-only">Lesson </span>
          {row.lesson}
        </span>
      </Link>
    );
  return (
    <a href={manualLink(row.manual!)} target="_blank" rel="noreferrer" className={`${LINK} text-muted`}>
      <span>
        Manual<span className="sr-only"> about {row.name}, in a new tab</span>
      </span>
    </a>
  );
}

/** Every modifier of `MODIFIER_GROUPS` with what it does. `lessons` maps "2-05" to its id and title. */
export default function ModifierList({ lessons }: { lessons: Lessons }) {
  const [typed, setTyped] = useState("");
  const titles = Object.fromEntries(Object.entries(lessons).map(([number, { title }]) => [number, title]));
  const groups = findModifiers(typed, titles);
  const count = groups.reduce((sum, group) => sum + group.rows.length, 0);

  return (
    <>
      <SearchField label="Search for a modifier or for what you want to do" value={typed} onChange={setTyped} found={`${count} ${count === 1 ? "modifier" : "modifiers"} found`} />
      {count === 0 && <p className="mt-6">No modifier found. Try another word, such as &quot;bend&quot; or &quot;copies&quot;.</p>}
      <div className="mt-4 grid gap-0.5">
        {groups.map((group) => (
          <section key={group.id} aria-labelledby={group.id} className="rounded-md bg-card">
            <div className="rounded-md bg-head px-3 py-2.5">
              <h2 id={group.id} className="font-display text-xl font-semibold">
                {group.name}
              </h2>
              <p className="text-sm text-muted">{group.about}</p>
            </div>
            <ul className="p-1">
              {group.rows.map((row) => (
                <li key={row.name} className="grid grid-cols-[11.5rem_1fr_auto] items-center gap-x-3 px-2 py-1.5 max-sm:grid-cols-[1fr_auto]">
                  <span className={row.lesson ? "font-semibold" : undefined}>{row.name}</span>
                  <span className="leading-snug max-sm:order-last max-sm:col-span-2">{row.does}</span>
                  <WhereTo row={row} lessons={lessons} />
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </>
  );
}
