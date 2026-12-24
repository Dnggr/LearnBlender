export const TAPPED_STORE = "blearn:tapped:v1";

/** Whether a number on a model was ever tapped in this browser. Then the line that says so is not needed any more. */
export function hasTapped(storage?: Storage): boolean {
  try {
    // localStorage is looked up in here because a browser can throw on access.
    return (storage ?? localStorage).getItem(TAPPED_STORE) !== null;
  } catch {
    return false;
  }
}

/** Does not throw if it can't be saved. */
export function saveTapped(storage?: Storage): void {
  try {
    (storage ?? localStorage).setItem(TAPPED_STORE, "1");
  } catch {
    // Storage is full or blocked, so the line is back on the next visit.
  }
}
