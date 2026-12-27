import Link from "next/link";

const PAGES = [
  { href: "/keys", label: "Keys" },
  { href: "/modifiers", label: "Modifiers" },
];

/** The two pages where a learner looks something up. In the site navigation both are behind Keys. */
export default function LookUpNav({ active }: { active: string }) {
  return (
    <nav aria-label="Look up" className="mb-6 flex gap-0.5 text-sm">
      {PAGES.map(({ href, label }) => (
        <Link
          key={href}
          href={href}
          aria-current={href === active ? "page" : undefined}
          className={`flex min-h-9 items-center rounded-sm px-4 ${href === active ? "bg-card font-semibold" : "bg-head text-muted transition-colors hover:text-fg"}`}
        >
          {label}
        </Link>
      ))}
    </nav>
  );
}
