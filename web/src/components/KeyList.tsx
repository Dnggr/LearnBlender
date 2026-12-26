"use client";

import Link from "next/link";
import { useState } from "react";
import { KEY_GROUPS } from "@/lib/keyList";
import { matches } from "@/lib/search";
import SearchField from "./SearchField";

/** The keys as keycaps, in one line. */
const Caps = ({ keys }: { keys: string }) => (
  <span className="inline-flex flex-wrap items-center gap-1">
    {keys.split(/( \+ |, )/).map((part, i) =>
      i % 2 === 0 ? (
        <kbd key={i} className="key-chip">
          {part}
        </kbd>
      ) : (
        <span key={i} className="text-sm text-muted">
          {part === ", " ? "then" : "+"}
        </span>
      ),
    )}
  </span>
);

/** Every key of `KEY_GROUPS` with what it does and the lesson that teaches it. `lessons` maps "2-05" to its id and title. */
export default function KeyList({ lessons }: { lessons: Record<string, { id: string; title: string }> }) {
  const [typed, setTyped] = useState("");
  const groups = KEY_GROUPS.map((group) => ({
    ...group,
    rows: group.rows.filter((row) => matches(typed, `${group.name} ${row.keys} ${row.does} ${row.lesson} ${lessons[row.lesson]?.title ?? ""}`)),
  })).filter((group) => group.rows.length > 0);
  const count = groups.reduce((sum, group) => sum + group.rows.length, 0);

  return (
    <>
      <SearchField label="Search for a key or for what you want to do" value={typed} onChange={setTyped} found={`${count} ${count === 1 ? "key" : "keys"} found`} />
      {count === 0 && <p className="mt-6">No key found. Try another word, such as &quot;move&quot; or &quot;select&quot;.</p>}
      <div className="mt-4 grid gap-0.5">
        {groups.map((group) => (
          <section key={group.id} aria-labelledby={group.id} className="rounded-md bg-card">
            <div className="rounded-md bg-head px-3 py-2.5">
              <h2 id={group.id} className="font-display text-xl font-semibold">
                {group.name}
              </h2>
              <p className="text-sm text-muted">{group.where}</p>
            </div>
            <ul className="p-1">
              {group.rows.map((row) => (
                <li key={row.keys} className="grid grid-cols-[13.5rem_1fr_auto] items-center gap-x-3 px-2 py-1.5 max-sm:grid-cols-[1fr_auto]">
                  <Caps keys={row.keys} />
                  <span className="leading-snug max-sm:order-last max-sm:col-span-2">{row.does}</span>
                  <Link
                    href={`/learn/${lessons[row.lesson].id}`}
                    title={lessons[row.lesson].title}
                    className="grid min-h-8 place-items-center rounded-sm px-2 text-sm text-accent-text underline-offset-4 hover:underline"
                  >
                    <span>
                      <span className="sr-only">Lesson </span>
                      {row.lesson}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </>
  );
}
