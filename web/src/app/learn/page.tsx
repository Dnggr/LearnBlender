import type { Metadata } from "next";
import BackupPanel from "@/components/BackupPanel";
import LessonList from "@/components/LessonList";
import SiteNav from "@/components/SiteNav";
import { LESSON_ROWS, LESSON_ROWS_WITH_WORDS } from "@/lib/allLessons";

export const metadata: Metadata = {
  title: "Lessons",
  description: "All Blearn lessons in order, from your first steps in Blender to a character that moves in Unity.",
};

export default function LessonsPage() {
  return (
    <>
      <SiteNav active="/learn" />
      <main id="content" className="area pt-8 md:pt-12 pb-28 md:pb-16">
        <h1 className="font-display text-4xl md:text-5xl font-semibold">Lessons</h1>
        <p className="mt-4 text-muted leading-relaxed">Thirteen levels. The first ten go from your first steps in Blender to a painted character that fights in Unity, in an arena of your own. Go from top to bottom, or open any lesson you like.</p>
        <LessonList lessons={LESSON_ROWS_WITH_WORDS} />
        <BackupPanel lessons={LESSON_ROWS} />
      </main>
    </>
  );
}
