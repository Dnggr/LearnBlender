import { keyInWords, shortcutInWords } from "@/lib/spoken";

/** The heading of a screen. */
export function ScreenTitle({ children }: { children: React.ReactNode }) {
  return <h1 className="font-display text-2xl leading-tight font-semibold">{children}</h1>;
}

export function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-8 first:mt-0">
      <h2 className="font-display text-xl font-semibold">{title}</h2>
      {children}
    </section>
  );
}

/** Keys drawn as caps. A screen reader gets them as one line, and not a cap at a time. */
function Caps({ words, className, children }: { words: string; className: string; children: React.ReactNode }) {
  return (
    <>
      <span className="sr-only">{words}</span>
      <span aria-hidden className={className}>
        {children}
      </span>
    </>
  );
}

/** Keys to press one after another. */
export function Keys({ keys }: { keys: string[] }) {
  if (keys.length === 0) return null;
  return (
    <p className="mt-3">
      <Caps words={keys.map(keyInWords).join(", then ")} className="flex flex-wrap gap-1.5">
        {keys.map((key, i) => (
          <kbd key={i} className="key-chip">
            {key}
          </kbd>
        ))}
      </Caps>
    </p>
  );
}

/** "Ctrl + A" as keycaps that are held together, and "Tab, 3" as one after the other. */
export function Combination({ keys, className = "" }: { keys: string; className?: string }) {
  return (
    <Caps words={shortcutInWords(keys)} className="inline-flex flex-wrap items-center gap-1">
      {keys.split(/( \+ |, )/).map((part, i) =>
        i % 2 === 0 ? (
          <kbd key={i} className="key-chip">
            {part}
          </kbd>
        ) : (
          <span key={i} className={className}>
            {part === ", " ? "then" : "+"}
          </span>
        ),
      )}
    </Caps>
  );
}

/** The hotkey as keycaps ("Ctrl + A" together, "Tab, 3" one after the other), and the menu path that does the same thing. */
export function Shortcut({ keys, menu }: { keys?: string; menu?: string }) {
  if (!keys && !menu) return null;
  return (
    <p className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1.5 text-muted">
      {keys && <Combination keys={keys} />}
      {keys && menu && <span>or</span>}
      {menu && <span className="font-medium text-fg/85">{menu}</span>}
    </p>
  );
}
