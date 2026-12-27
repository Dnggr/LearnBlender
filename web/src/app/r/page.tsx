import type { Metadata } from "next";
import ResultApp from "@/components/ResultApp";
import SiteNav from "@/components/SiteNav";
import { RESULT_LESSONS } from "@/lib/allLessons";

export const metadata: Metadata = {
  title: "Your result",
  description: "The result of an exercise checked by the Blearn extension.",
  robots: { index: false }, // empty without a result
};

export default function ResultPage() {
  return (
    <>
      <SiteNav />
      <main id="content" className="area pt-8 md:pt-16 pb-28 md:pb-16">
        <ResultApp lessons={RESULT_LESSONS} />
      </main>
    </>
  );
}
