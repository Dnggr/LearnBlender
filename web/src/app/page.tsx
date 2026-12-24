import Link from "next/link";
import HomeProgress from "@/components/HomeProgress";
import SiteNav from "@/components/SiteNav";
import { LESSONS, lessonNumber } from "@/lib/lessons";

export default function Home() {
  return (
    <>
      <SiteNav active="/" />
      <main className="flex-1 w-full mx-auto max-w-6xl px-5 pt-10 md:pt-24 pb-28 md:pb-16">
        <h1 className="font-[family-name:var(--font-display)] text-[2.6rem] sm:text-6xl lg:text-7xl font-bold leading-[0.98] tracking-[-0.03em]">
          Learn Blender
          <br />
          <span className="text-muted">by building things.</span>
        </h1>
        <p className="mt-6 text-base sm:text-lg text-muted max-w-[34rem] leading-relaxed">
          Click any part of a 3D model to see how it was made, then build it yourself. The Blearn extension checks your work inside Blender and tells you what to fix.
        </p>
        <HomeProgress lessons={LESSONS.map((l) => ({ id: l.id, name: `${lessonNumber(l)} ${l.title}` }))} />
        <p className="mt-10 text-sm text-muted max-w-[34rem] leading-relaxed">
          First time here?{" "}
          <Link href="/extension" className="text-accent underline underline-offset-4">
            Install the extension
          </Link>{" "}
          first. Blearn is free, needs no account and saves your progress in this browser.
        </p>
      </main>
    </>
  );
}
