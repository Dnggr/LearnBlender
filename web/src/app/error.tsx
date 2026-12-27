"use client";

import Link from "next/link";
import SiteNav from "@/components/SiteNav";

/** In place of a page that broke. What the browser has saved is not touched. */
export default function ErrorPage({ retry }: { error: unknown; retry: () => void }) {
  return (
    <>
      <SiteNav />
      <main id="content" className="area pt-8 md:pt-16 pb-28 md:pb-16">
        <h1 className="font-display text-4xl md:text-5xl font-semibold">This page stopped working</h1>
        <p className="mt-4 text-muted leading-relaxed">Something went wrong on this page. Your progress is still saved in this browser.</p>
        <div className="mt-8 flex flex-wrap gap-3">
          <button type="button" onClick={() => retry()} className="btn btn-primary px-6 py-3.5 text-base">
            Try again
          </button>
          <Link href="/learn" className="btn btn-ghost px-6 py-3.5 text-base">
            Go to the lessons
          </Link>
        </div>
      </main>
    </>
  );
}
