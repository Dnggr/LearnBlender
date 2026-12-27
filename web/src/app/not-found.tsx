import type { Metadata } from "next";
import Link from "next/link";
import SiteNav from "@/components/SiteNav";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <>
      <SiteNav />
      <main id="content" className="area pt-8 md:pt-16 pb-28 md:pb-16">
        <h1 className="font-display text-4xl md:text-5xl font-semibold">Page not found</h1>
        <p className="mt-4 text-muted leading-relaxed">There is no page or lesson at this address.</p>
        <Link href="/" className="btn btn-primary mt-8 px-6 py-3.5 text-base">
          Go to the home page
        </Link>
      </main>
    </>
  );
}
