/** A field that makes the list under it shorter while the learner types. `found` is read out by a screen reader. */
export default function SearchField({ label, value, onChange, found }: { label: string; value: string; onChange: (typed: string) => void; found: string }) {
  return (
    <div className="mt-6">
      <label className="text-sm text-muted" htmlFor="search">
        {label}
      </label>
      <input
        id="search"
        type="search"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => e.key === "Escape" && onChange("")}
        autoComplete="off"
        className="mt-1 block min-h-11 w-full rounded-md border border-field bg-head px-3 text-fg"
      />
      <p role="status" className="sr-only">
        {value.trim() && found}
      </p>
    </div>
  );
}
