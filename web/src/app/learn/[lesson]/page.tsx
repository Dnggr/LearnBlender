import type { Metadata } from "next";
import { notFound } from "next/navigation";
import LessonView from "@/components/LessonView";
import { getLesson, LESSONS } from "@/lib/lessons";

export const generateStaticParams = () => LESSONS.map((l) => ({ lesson: l.id }));
/** Any other address is a 404. */
export const dynamicParams = false;

export async function generateMetadata({ params }: PageProps<"/learn/[lesson]">): Promise<Metadata> {
  const lesson = getLesson((await params).lesson);
  if (!lesson) notFound();
  return { title: lesson.title, description: lesson.goal.caption };
}

export default async function LessonPage({ params }: PageProps<"/learn/[lesson]">) {
  const lesson = getLesson((await params).lesson);
  if (!lesson) notFound();
  return (
    // As tall as the window: the picture stays where it is, and the text scrolls inside. A lesson has its own bars.
    <div className="flex h-dvh flex-col overflow-clip">
      <noscript>
        <p className="bg-head px-4 py-2 text-sm">The 3D model and the Next button need JavaScript. Without it, all the steps are listed here.</p>
        <ol className="max-h-[50dvh] list-decimal overflow-y-auto px-10 py-4">
          {lesson.steps.map((step) => (
            <li key={step.id} className="mt-3">
              {step.text}
            </li>
          ))}
        </ol>
      </noscript>
      <LessonView lesson={lesson} />
    </div>
  );
}
