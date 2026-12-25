import Link from "next/link";
import HomeProgress from "@/components/HomeProgress";
import SiteNav from "@/components/SiteNav";
import { LESSON_ROWS } from "@/lib/lessons";

export default function Home() {
  return (
    <>
      <SiteNav active="/" />
      <main className="area area-wide pt-10 md:pt-24 pb-28 md:pb-16">
        <h1 className="font-display text-[2.6rem] sm:text-6xl lg:text-7xl font-semibold leading-none">
          Learn Blender
          <br />
          <span className="text-muted">by building things.</span>
        </h1>
        <p className="mt-6 text-base sm:text-lg text-muted max-w-[34rem] leading-relaxed">
          Click any part of a 3D model to see how it was made, then build it yourself. The Blearn extension checks your work inside Blender and tells you what to fix.
        </p>
        <HomeProgress lessons={LESSON_ROWS} />
        <p className="mt-10 text-sm text-muted max-w-[34rem] leading-relaxed">
          First time here?{" "}
          <Link href="/extension" className="text-accent-text underline underline-offset-4">
            Install the extension
          </Link>{" "}
          first. Blearn is free, needs no account and saves your progress in this browser.
        </p>
        <Link href="/resources" className="mt-1 inline-flex min-h-11 items-center text-sm text-accent-text underline underline-offset-4">
          Free models, textures and places to get help
        </Link>
      </main>
    </>
  );
}
