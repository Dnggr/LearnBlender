import Link from "next/link";
import HomeModel from "@/components/HomeModel";
import HomeProgress from "@/components/HomeProgress";
import SiteNav from "@/components/SiteNav";
import { getLesson, LESSON_ROWS } from "@/lib/allLessons";
import { lessonNumber } from "@/lib/lessons";

/** The lesson whose model is on this page. Its checks and mistakes stay out of what the browser downloads. */
const SHOWN = { ...getLesson("2-11-fire-brazier")!, checks: [], mistakes: [] };

export default function Home() {
  return (
    <>
      <SiteNav active="/" />
      <main className="area area-wide grid content-center items-center gap-12 py-10 lg:grid-cols-2">
        <div>
          <h1 className="font-display text-[2.6rem] sm:text-6xl xl:text-7xl font-semibold leading-none">
            Learn Blender
            <br />
            <span className="text-muted">by building things.</span>
          </h1>
          <p className="mt-6 text-base sm:text-lg text-muted max-w-[34rem] leading-relaxed">
            Click any part of a 3D model to see how it was made, then build it yourself. The Blearn extension checks your work inside Blender and tells you what to fix.
          </p>
          <HomeProgress lessons={LESSON_ROWS} />
          <p className="mt-10 text-sm text-muted max-w-[34rem] leading-relaxed">
            The first lesson also shows how to{" "}
            <Link href="/extension" className="text-accent-text underline underline-offset-4">
              install the extension
            </Link>
            . Blearn is free, needs no account and saves your progress in this browser.
          </p>
          <Link href="/resources" className="mt-1 inline-flex min-h-11 items-center text-sm text-accent-text underline underline-offset-4">
            Free models, textures and places to get help
          </Link>
        </div>
        <HomeModel lesson={SHOWN} number={lessonNumber(SHOWN)} />
      </main>
    </>
  );
}
