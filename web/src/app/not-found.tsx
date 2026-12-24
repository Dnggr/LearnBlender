import Link from "next/link";
import SiteNav from "@/components/SiteNav";

export default function NotFound() {
  return (
    <>
      <SiteNav />
      <main className="flex-1 w-full mx-auto max-w-2xl px-5 pt-8 md:pt-16 pb-28 md:pb-16">
        <h1 className="font-[family-name:var(--font-display)] text-4xl md:text-5xl font-bold tracking-tight">Page not found</h1>
        <p className="mt-4 text-muted leading-relaxed">There is no page or lesson at this address.</p>
        <Link href="/" className="btn btn-primary mt-8 px-6 py-3.5 text-base">
          Go to the home page
        </Link>
      </main>
    </>
  );
}
