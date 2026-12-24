import type { Metadata } from "next";
import ResultApp from "@/components/ResultApp";
import SiteNav from "@/components/SiteNav";

export const metadata: Metadata = {
  title: "Your result",
  description: "The result of an exercise checked by the Blearn extension.",
};

export default function ResultPage() {
  return (
    <>
      <SiteNav />
      <main className="flex-1 w-full mx-auto max-w-2xl px-5 pt-8 md:pt-16 pb-28 md:pb-16">
        <ResultApp />
      </main>
    </>
  );
}
