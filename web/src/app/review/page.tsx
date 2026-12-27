import type { Metadata } from "next";
import ReviewApp from "@/components/ReviewApp";
import SiteNav from "@/components/SiteNav";
import { LESSONS } from "@/lib/allLessons";
import { lessonNumber } from "@/lib/lessons";

export const metadata: Metadata = {
  title: "Review",
  description: "The keys and words of the lessons you passed, asked again just before you would forget them.",
};

const GROUPS = LESSONS.map((lesson) => ({ id: lesson.id, number: lessonNumber(lesson), title: lesson.title, cards: lesson.cards }));

export default function ReviewPage() {
  return (
    <>
      <SiteNav active="/review" />
      <main id="content" className="area pt-8 md:pt-12 pb-28 md:pb-16">
        <h1 className="font-display text-4xl md:text-5xl font-semibold">Review</h1>
        <p className="mt-4 text-muted leading-relaxed">Keys and words from the lessons you passed. Answer in your head, then look. What you know comes back later each time, and what you don&apos;t know comes back at once.</p>
        <ReviewApp groups={GROUPS} />
      </main>
    </>
  );
}
