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
    <>
      <SiteNav active="/learn/2-03-extrude" />
      <Suspense fallback={<main className="area area-wide pt-8 text-muted">Loading the lesson…</main>}>
        <LessonFromParams params={params} />
      </Suspense>
    </>
  );
}

async function LessonFromParams({ params }: { params: Promise<{ lesson: string }> }) {
  const lesson = getLesson((await params).lesson);
  if (!lesson) notFound();
  return <LessonView lesson={lesson} />;
}
