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
    <div role="status" className="flex h-8 shrink-0 items-center justify-between gap-3 bg-[#232323] px-3 text-xs whitespace-nowrap text-[#e6e6e6]">
      {loading ? (
        <p>Loading the 3D model</p>
      ) : hint !== undefined ? (
        <p className="truncate">{hint}</p>
      ) : !hasParts && onShowFinished ? (
        <>
          <p>No parts to tap in this step</p>
          {/* 44 px to tap, 32 px to see */}
          <button type="button" onClick={onShowFinished} className="relative underline underline-offset-4 after:absolute after:-inset-x-2 after:-inset-y-3.5">
            See the finished model
          </button>
        </>
      ) : (
        <>
          {hasParts && <p>Tap a part to see how it is made</p>}
          <p className="text-[#a9a9a9]">Drag to turn</p>
        </>
      )}
    </div>
  );
}
