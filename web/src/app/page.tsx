import Link from "next/link";
import HomeModel from "@/components/HomeModel";
import HomeProgress from "@/components/HomeProgress";
import SiteNav from "@/components/SiteNav";
import { getLesson, LESSON_ROWS } from "@/lib/allLessons";
import { lessonNumber } from "@/lib/lessons";

/** The lesson whose model is on this page. Its checks and mistakes stay out of what the browser downloads. */
const SHOWN = { ...getLesson("2-11-fire-brazier")!, checks: [], mistakes: [] };

/** The last lesson: its picture is the goal of the whole course. */
const GOAL = getLesson("10-08-finished-fighter")!;

export default function Home() {
  return (
    <>
      <SiteNav active="/" />
      <main id="content" className="area area-wide grid content-center items-center gap-12 py-10 lg:grid-cols-2">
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
        <section aria-labelledby="goal" className="mt-6 grid items-center gap-6 lg:col-span-2 lg:mt-16 lg:grid-cols-[3fr_2fr] lg:gap-12">
          {/* eslint-disable-next-line @next/next/no-img-element -- small already, and the lesson uses the same file */}
          <img src={`/lessons/${GOAL.id}/${GOAL.goal.render!.file}`} alt={GOAL.goal.render!.label} width={1280} height={720} loading="lazy" className="h-auto w-full rounded-md border-2 border-line" />
          <div>
            <h2 id="goal" className="font-display text-3xl sm:text-4xl font-semibold leading-tight">You start with a gray cube and finish with this.</h2>
            <p className="mt-4 text-base text-muted max-w-[34rem] leading-relaxed">
              {LESSON_ROWS.length} lessons in 13 levels: modeling, materials, light, sculpting, bones, movement and an arena. In level 10 you finish your own fighter, in a picture, in a video and ready for Unity. After that come more tools: modifiers, physics and drawing.
            </p>
            <Link href="/learn" className="mt-3 inline-flex min-h-11 items-center text-accent-text underline underline-offset-4">
              See all lessons
            </Link>
          </div>
        </section>
      </main>
    </>
  );
}
