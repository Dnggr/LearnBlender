/** True when every word of what the learner typed is somewhere in the text. Nothing typed finds everything. */
export function matches(typed: string, text: string): boolean {
  const inside = text.toLowerCase();
  return typed.toLowerCase().split(/\s+/).every((word) => inside.includes(word));
}
