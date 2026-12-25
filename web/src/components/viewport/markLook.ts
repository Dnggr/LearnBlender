/**
 * How the round mark of a number is drawn inside its tap area of 44 px. On a phone the model is small, so the marks
 * are small too and their numbers are in pixels. From the `md` width on there is room for larger ones.
 */
export const MARK_LOOKS = {
  /** the part that is open */
  open: "size-[28px] bg-select text-[14px] ring-2 ring-white md:size-[36px] md:text-base md:ring-2",
  /** a part of the step on show */
  own: "size-[24px] bg-white text-[13px] ring-2 ring-white/40 md:size-[32px] md:text-sm md:ring-4 md:group-hover:size-[36px]",
  /** a part of another step */
  other: "size-[20px] bg-fg text-[12px] ring-2 ring-black/50 md:size-[24px] md:text-xs md:ring-2 md:group-hover:size-[28px]",
};

export const markLook = (open: boolean, own: boolean): string => (open ? MARK_LOOKS.open : own ? MARK_LOOKS.own : MARK_LOOKS.other);
