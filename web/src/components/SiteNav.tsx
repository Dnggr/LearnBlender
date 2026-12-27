import Link from "next/link";
import { Logo } from "./ui";

type IconProps = { className?: string };
const stroke = { fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round" } as const;

const LINKS: { href: string; label: string; icon: (p: IconProps) => React.ReactNode }[] = [
  {
    href: "/",
    label: "Home",
    icon: (p) => (
      <svg viewBox="0 0 24 24" {...stroke} {...p}>
        <path d="M4 11 12 4l8 7v8.5a1 1 0 0 1-1 1h-4.5V15h-5v5.5H5a1 1 0 0 1-1-1V11Z" />
      </svg>
    ),
  },
  {
    href: "/learn",
    label: "Lessons",
    icon: (p) => (
      <svg viewBox="0 0 24 24" {...stroke} {...p}>
        <path d="M12 2.8 20.2 7v10L12 21.2 3.8 17V7L12 2.8Z" />
        <path d="M3.8 7 12 11.3 20.2 7M12 11.3v9.9" />
      </svg>
    ),
  },
  {
    href: "/review",
    label: "Review",
    icon: (p) => (
      <svg viewBox="0 0 24 24" {...stroke} {...p}>
        <path d="M4 8.5h13a1 1 0 0 1 1 1v9.5a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9.5a1 1 0 0 1 1-1ZM7 4.5h13a1 1 0 0 1 1 1V15" />
      </svg>
    ),
  },
  {
    href: "/keys",
    label: "Keys",
    icon: (p) => (
      <svg viewBox="0 0 24 24" {...stroke} {...p}>
        <path d="M4 6h16a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1ZM7 10h.01M12 10h.01M17 10h.01M8 14h8" />
      </svg>
    ),
  },
  {
    href: "/extension",
    label: "Extension",
    icon: (p) => (
      <svg viewBox="0 0 24 24" {...stroke} {...p}>
        <path d="M12 3.5v11M7.5 10.5 12 15l4.5-4.5M4 16.5v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" />
      </svg>
    ),
  },
  {
    href: "/resources",
    label: "Resources",
    icon: (p) => (
      <svg viewBox="0 0 24 24" {...stroke} {...p}>
        <path d="M12 6.5C10 5 7 4.5 3.5 4.5v14c3.5 0 6.5.5 8.5 2 2-1.5 5-2 8.5-2v-14C17 4.5 14 5 12 6.5ZM12 6.5v14" />
      </svg>
    ),
  },
];

/**
 * Site navigation: a top bar with links on desktop, and a bottom tab bar on
 * phones (within thumb reach). Pages using it should leave room at the bottom
 * on small screens (`pb-24 md:pb-…`).
 *
 * A lesson does not have it: `lesson/TopLine.tsx` is the only bar at the top there.
 */
export default function SiteNav({ active, children, tabs = true }: { active?: string; children?: React.ReactNode; tabs?: boolean }) {
  return (
    <>
      {/* Seen only with the keyboard: the first Tab of a page jumps over the links. */}
      <a href="#content" className="btn btn-primary sr-only focus:not-sr-only focus:fixed focus:top-1 focus:left-1 focus:z-50 focus:px-4 focus:py-2">
        Skip to content
      </a>
      <header className="shrink-0 bg-head pt-[env(safe-area-inset-top)]">
        <div className="mx-auto flex h-12 w-full max-w-6xl items-center justify-between gap-3 px-5">
          <Logo />
          <div className="flex h-full items-center gap-5">
            <nav className="hidden h-full items-end gap-0.5 text-sm md:flex" aria-label="Main">
              {LINKS.map((l) => (
                <Link
                  key={l.href}
                  href={l.href}
                  aria-current={l.href === active ? "page" : undefined}
                  className={`flex h-11 items-center rounded-t-md px-4 transition-colors focus-visible:-outline-offset-2 ${l.href === active ? "bg-panel text-fg font-semibold" : "text-muted hover:text-fg hover:bg-white/5"}`}
                >
                  {l.label}
                </Link>
              ))}
            </nav>
            {children}
          </div>
        </div>
      </header>

      {tabs && (
        <nav
          aria-label="Main"
          className="fixed inset-x-0 bottom-0 z-40 border-t-2 border-gap bg-head pb-[env(safe-area-inset-bottom)] md:hidden low:static low:overflow-clip"
        >
          <ul className="grid grid-cols-6">
            {LINKS.map((l) => {
              const on = l.href === active;
              return (
                <li key={l.href}>
                  <Link
                    href={l.href}
                    aria-current={on ? "page" : undefined}
                    className={`flex flex-col items-center gap-0.5 pt-2 pb-1.5 text-[11px] focus-visible:-outline-offset-2 ${on ? "text-accent-text font-semibold" : "text-muted"}`}
                  >
                    {l.icon({ className: "w-[22px] h-[22px]" })}
                    {l.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      )}
    </>
  );
}
