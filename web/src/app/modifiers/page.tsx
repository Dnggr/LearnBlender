import type { Metadata } from "next";
import LookUpNav from "@/components/LookUpNav";
import ModifierList from "@/components/ModifierList";
import SiteNav from "@/components/SiteNav";
import { LESSON_ROWS } from "@/lib/allLessons";

export const metadata: Metadata = {
  title: "Modifiers",
  description: "All modifiers of Blender 5.2 in one line each: what they do, and the lesson that teaches the important ones.",
};

const LESSONS_BY_NUMBER = Object.fromEntries(LESSON_ROWS.map(({ number, id, title }) => [number, { id, title }]));

export default function ModifiersPage() {
  return (
    <>
      <SiteNav active="/keys" />
      <main id="content" className="area pt-8 md:pt-12 pb-28 md:pb-16">
        <LookUpNav active="/modifiers" />
        <h1 className="font-display text-4xl md:text-5xl font-semibold">Modifiers</h1>
        <p className="mt-4 text-muted leading-relaxed">
          A modifier changes how a model looks, and the mesh under it stays as it was. You find them all in the tab with the blue wrench, in the menu Add Modifier. The number at the right opens the lesson that teaches it. The others have a page in Blender&apos;s manual.
        </p>
        <ModifierList lessons={LESSONS_BY_NUMBER} />
      </main>
    </>
  );
}
