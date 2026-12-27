import type { Metadata } from "next";
import SiteNav from "@/components/SiteNav";
import { RESOURCE_GROUPS, RESOURCES, type Resource } from "@/lib/resources";

export const metadata: Metadata = {
  title: "Free resources",
  description: "Free downloads, models, textures and places to get help while you learn Blender.",
};

const LICENCES = [
  { name: "CC0", url: "https://creativecommons.org/publicdomain/zero/1.0/", meaning: "Use it for anything. No credit needed." },
  { name: "CC BY", url: "https://creativecommons.org/licenses/by/4.0/", meaning: "Use it for anything, but credit the author, link to the license and say what you changed." },
  { name: "CC BY-SA", url: "https://creativecommons.org/licenses/by-sa/4.0/", meaning: "The same as CC BY, and if you share your changed version, it must have the same license." },
];

/** A link to another site. It opens in a new tab, and says so to a screen reader. */
const Outside = ({ href, children }: { href: string; children: React.ReactNode }) => (
  <a
    href={href}
    target="_blank"
    rel="noopener noreferrer"
    className="inline-flex min-h-11 items-center gap-1.5 rounded-sm font-semibold text-accent-text underline-offset-4 hover:underline"
  >
    {children}
    <svg aria-hidden viewBox="0 0 24 24" width={14} height={14} fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" className="shrink-0">
      <path d="M8 16 17 7M9 7h8v8" />
    </svg>
    <span className="sr-only">(another site, opens in a new tab)</span>
  </a>
);

const Entry = ({ resource }: { resource: Resource }) => (
  <li className="px-3 pt-1 pb-3">
    <h3>
      <Outside href={resource.url}>{resource.name}</Outside>
    </h3>
    <p className="leading-relaxed">{resource.about}</p>
    <p className="mt-1 text-sm leading-relaxed text-muted">{resource.terms}</p>
  </li>
);

export default function ResourcesPage() {
  return (
    <>
      <SiteNav active="/resources" />
      <main id="content" className="area pt-8 md:pt-12 pb-28 md:pb-16">
        <h1 className="font-display text-4xl md:text-5xl font-semibold">Free resources</h1>
        <p className="mt-4 text-muted leading-relaxed">
          Free things from other sites that help while you learn. You don&apos;t need any of them for the lessons, except Blender itself. The links open in a new tab.
        </p>
        <div className="mt-6 grid gap-0.5">
          {RESOURCE_GROUPS.map((group) => (
            <section key={group.id} aria-labelledby={group.id} className="rounded-md bg-card">
              <h2 id={group.id} className="rounded-md bg-head px-3 py-2.5 font-display text-xl font-semibold">
                {group.name}
              </h2>
              <ul className="py-1">
                {RESOURCES.filter((r) => r.group === group.id).map((r) => (
                  <Entry key={r.url} resource={r} />
                ))}
              </ul>
            </section>
          ))}
        </div>

        <h2 className="mt-12 font-display text-2xl font-semibold">What the licenses mean</h2>
        <p className="mt-3 text-muted leading-relaxed">In short. The links go to the summary of each license. Check the license of a file on its own page before you use it, because it can change.</p>
        <dl className="mt-3 grid gap-2">
          {LICENCES.map((l) => (
            <div key={l.name}>
              <dt>
                <Outside href={l.url}>{l.name}</Outside>
              </dt>
              <dd className="text-muted leading-relaxed">{l.meaning}</dd>
            </div>
          ))}
        </dl>
      </main>
    </>
  );
}
