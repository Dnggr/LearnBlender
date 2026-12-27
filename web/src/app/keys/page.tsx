import type { Metadata } from "next";
import KeyList from "@/components/KeyList";
import LookUpNav from "@/components/LookUpNav";
import SiteNav from "@/components/SiteNav";
import { LESSON_ROWS } from "@/lib/allLessons";

export const metadata: Metadata = {
  title: "Keys",
  description: "The keys of Blender that the lessons use, what each one does, and the lesson that teaches it.",
};

const LESSONS_BY_NUMBER = Object.fromEntries(LESSON_ROWS.map(({ number, id, title }) => [number, { id, title }]));

export default function KeysPage() {
  return (
    <>
      <SiteNav active="/keys" />
      <main id="content" className="area pt-8 md:pt-12 pb-28 md:pb-16">
        <LookUpNav active="/keys" />
        <h1 className="font-display text-4xl md:text-5xl font-semibold">Keys</h1>
        <p className="mt-4 text-muted leading-relaxed">
          Forgot a key? Look it up here. The number at the right opens the lesson that teaches it. No numpad? The front, right, top and bottom views are also in the menu View &gt; Viewpoint, at the top of the viewport.
        </p>
        <KeyList lessons={LESSONS_BY_NUMBER} />
      </main>
    </>
  );
}
