import Link from "next/link";
import { lessonNumber, type Lesson } from "@/lib/lessons";
import { ScreenTitle } from "../LessonParts";

/** What the lesson makes, and why. */
export default function StartScreen({ lesson }: { lesson: Lesson }) {
  return (
    <>
      <p className="text-sm text-muted">Lesson {lessonNumber(lesson)}</p>
      <ScreenTitle>{lesson.title}</ScreenTitle>
      <p className="mt-3 text-lg leading-normal">{lesson.goal.caption}</p>
      <p className="mt-3 leading-relaxed">
        You need Blender 5.2 or newer on your PC, with the Blearn extension.{" "}
        <Link href="/extension" className="relative py-3.5 text-accent-text underline underline-offset-4">
          Install the extension
        </Link>
      </p>
      <p className="mt-3 leading-relaxed text-muted">{lesson.why}</p>
    </>
  );
}
