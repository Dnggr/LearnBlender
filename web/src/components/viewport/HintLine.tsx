interface HintLineProps {
  /** replaces the resting text */
  hint?: string;
  loading: boolean;
  /** whether the picture has parts to tap */
  hasParts: boolean;
  /** offered when there are no parts to tap */
  onShowFinished?(): void;
}

/** One line under the picture that says what can be done with it, as Blender's status bar does. */
export default function HintLine({ hint, loading, hasParts, onShowFinished }: HintLineProps) {
  return (
    <div role="status" className="@container flex h-8 shrink-0 items-center justify-between gap-3 bg-head px-3 text-xs whitespace-nowrap text-fg">
      {loading ? (
        <p>Loading the 3D model</p>
      ) : hint !== undefined ? (
        <p className="truncate">{hint}</p>
      ) : !hasParts && onShowFinished ? (
        <>
          <p>No parts to tap in this step</p>
          {/* 44 px to tap, 32 px to see. Under 1024 px it goes further up, because the sheet's handle needs the lower edge. */}
          <button type="button" onClick={onShowFinished} className="relative underline underline-offset-4 after:absolute after:-inset-x-2 after:-inset-y-3.5 max-lg:after:-top-6 max-lg:after:-bottom-1">
            See the finished model
          </button>
        </>
      ) : (
        <>
          {hasParts && (
            <>
              {/* the whole line does not fit on a phone */}
              <p className="@max-md:hidden">Tap a part to see how it is made</p>
              <p className="@md:hidden">Tap a part to play it</p>
              <p className="text-muted">Hold a part for more</p>
            </>
          )}
          <p className={`text-muted ${hasParts ? "@max-xs:hidden" : ""}`}>Drag to turn</p>
        </>
      )}
    </div>
  );
}
