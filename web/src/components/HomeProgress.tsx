"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { loadProgress, type Progress } from "@/lib/progress";
import { Icon } from "./ui";

/** The Continue button and progress count. Until progress is read it points at the first lesson. */
export default function HomeProgress({ lessons }: { lessons: { id: string; name: string }[] }) {
  const [progress, setProgress] = useState<Progress | null>(null);
  useEffect(() => {
    const read = () => setProgress(loadProgress());
    read();
    // "Send to site" opens a new tab, so a pass can arrive while this one is open.
    window.addEventListener("storage", read);
    return () => window.removeEventListener("storage", read);
  }, []);

  const passed = lessons.filter((l) => progress?.[l.id]).length;
  const next = lessons.find((l) => !progress?.[l.id]);
  const target = next ?? lessons[lessons.length - 1];

  return (
    <div className="mt-8">
      <Link href={`/learn/${target.id}`} className="btn btn-primary px-7 py-3.5 text-base">
        Continue
      </Link>
      <p className="mt-4 flex items-center gap-1.5 text-sm">
        {target.name}
        {!next && (
          <span className="inline-flex items-center gap-1 font-semibold text-good">
            <Icon.Check width={16} height={16} aria-hidden />
            Passed
          </span>
        )}
      </p>
      <p className="mt-1 text-sm text-muted">
        {progress ? `${passed} of ${lessons.length} ${lessons.length === 1 ? "lesson" : "lessons"} passed` : "Reading your progress…"}
      </p>
    </div>
  );
}
