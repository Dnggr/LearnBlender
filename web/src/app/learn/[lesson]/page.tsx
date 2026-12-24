import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import LessonView from "@/components/LessonView";
import SiteNav from "@/components/SiteNav";
import { getLesson, LESSONS } from "@/lib/lessons";

export const generateStaticParams = () => LESSONS.map((l) => ({ lesson: l.id }));

export async function generateMetadata({ params }: PageProps<"/learn/[lesson]">): Promise<Metadata> {
  const lesson = getLesson((await params).lesson);
  if (!lesson) notFound();
  return { title: lesson.title, description: lesson.goal.caption };
}

export default function LessonPage({ params }: PageProps<"/learn/[lesson]">) {
  return (
    // As tall as the window: the picture stays where it is, and the panel scrolls inside.
    <div className="flex h-dvh flex-col overflow-clip">
      <SiteNav active="/learn/2-03-extrude" docked />
      <Suspense fallback={<main className="area area-wide pt-8 text-muted">Loading the lesson…</main>}>
        <LessonFromParams params={params} />
      </Suspense>
    </div>
  );
}

async function LessonFromParams({ params }: { params: Promise<{ lesson: string }> }) {
  const lesson = getLesson((await params).lesson);
  if (!lesson) notFound();
  return <LessonView lesson={lesson} />;
}
