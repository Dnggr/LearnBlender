"use client";

import { useState } from "react";
import { backupFileName, makeBackup, restoreBackup } from "@/lib/backup";

const count = (n: number, thing: string) => `${n} ${thing}${n === 1 ? "" : "s"}`;

/** Saves the progress of this browser to a file, and adds one from another device. */
export default function BackupPanel() {
  const [message, setMessage] = useState("");

  const save = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(makeBackup(), null, 2)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = backupFileName();
    link.click();
    // Some browsers start the download only after this function is done.
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
    setMessage("The file is in your downloads. Send it to your other device and open it there.");
  };

  const open = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const input = e.currentTarget;
    const file = input.files?.[0];
    if (!file) return;
    try {
      const added = restoreBackup(await file.text());
      if (added) window.dispatchEvent(new Event("storage")); // the lists on this page read again
      setMessage(added ? `Added ${count(added.lessons, "lesson")} and ${count(added.cards, "review card")}. What you already had here is still there.` : "That is not a Blearn progress file.");
    } catch {
      setMessage("Your browser blocked saving. Allow this site to store data, then try again.");
    }
    input.value = ""; // so the same file can be chosen again
  };

  return (
    <section className="mt-10">
      <h2 className="font-display text-xl font-semibold">Move your progress</h2>
      <p className="mt-2 leading-relaxed text-muted">Your progress is only in this browser. To have it on your phone too, save it to a file here and open that file there.</p>
      <div className="mt-4 flex flex-wrap gap-2">
        <button type="button" onClick={save} className="btn btn-ghost min-h-11 px-5">
          Save to a file
        </button>
        <label className="btn btn-ghost min-h-11 cursor-pointer px-5 has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent-text">
          Open a file
          <input type="file" accept=".json,application/json" onChange={open} className="sr-only" />
        </label>
      </div>
      <p role="status" className="mt-3 min-h-6 text-sm">
        {message}
      </p>
    </section>
  );
}
