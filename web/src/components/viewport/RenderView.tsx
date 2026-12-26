import Image from "next/image";

interface RenderViewProps {
  /** the picture on show, or null while the 3D model is */
  src: string | null;
  /** describes the picture for screen readers */
  label: string;
  onChange(shown: boolean): void;
}

const CHOICES = [
  { name: "Render", shown: true },
  { name: "3D model", shown: false },
];

/** A picture that Blender rendered, over the 3D model, and the switch between the two. */
export default function RenderView({ src, label, onChange }: RenderViewProps) {
  return (
    <>
      {src && (
        <div className="absolute inset-0 bg-viewport">
          {/* The files are small and made for this, so the server has nothing to make smaller. */}
          <Image key={src} src={src} alt={label} fill unoptimized loading="eager" className="object-contain" />
        </div>
      )}
      <div role="group" aria-label="What the picture shows" className="absolute top-2 right-2 z-20 flex rounded-sm bg-field">
        {CHOICES.map(({ name, shown }) => {
          const pressed = (src !== null) === shown;
          return (
            <button
              key={name}
              type="button"
              aria-pressed={pressed}
              onClick={() => onChange(shown)}
              className={`min-h-11 rounded-sm px-3 text-sm ${pressed ? "bg-accent font-semibold text-white" : "text-fg hover:bg-white/5"} focus-visible:-outline-offset-2`}
            >
              {name}
            </button>
          );
        })}
      </div>
    </>
  );
}
