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

/** Keys to press one after another. */
export function Keys({ keys }: { keys: string[] }) {
  if (keys.length === 0) return null;
  return (
    <p className="mt-3 flex flex-wrap gap-1.5">
      {keys.map((key, i) => (
        <kbd key={i} className="key-chip">
          {key}
        </kbd>
      ))}
    </p>
  );
}

/** The hotkey as keycaps ("Ctrl + A" together, "Tab, 3" one after the other), and the menu path that does the same thing. */
export function Shortcut({ keys, menu }: { keys?: string; menu?: string }) {
  if (!keys && !menu) return null;
  return (
    <p className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1.5 text-muted">
      {keys && (
        <span className="inline-flex flex-wrap items-center gap-1">
          {keys.split(/( \+ |, )/).map((part, i) =>
            i % 2 === 0 ? (
              <kbd key={i} className="key-chip">
                {part}
              </kbd>
            ) : (
              <span key={i}>{part === ", " ? "then" : "+"}</span>
            ),
          )}
        </span>
      )}
      {keys && menu && "or"}
      {menu && <span className="font-medium text-fg/85">{menu}</span>}
    </p>
  );
}
