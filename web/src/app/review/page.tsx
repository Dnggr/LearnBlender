import type { Metadata } from "next";
import ReviewApp from "@/components/ReviewApp";
import SiteNav from "@/components/SiteNav";
import { allCards } from "@/lib/cards";

export const metadata: Metadata = {
  title: "Review",
  description: "The hotkeys and ideas of the lessons you passed, each one back just before you would forget it.",
};

export default function ReviewPage() {
  return (
    <>
      <SiteNav active="/review" />
      <main className="area pt-8 md:pt-12 pb-28 md:pb-16">
        <h1 className="font-display text-4xl md:text-5xl font-semibold">Review</h1>
        <ReviewApp cards={[...allCards().values()]} />
      </main>
    </>
  );
}
