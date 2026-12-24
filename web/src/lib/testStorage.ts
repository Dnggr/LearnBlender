/** Stand-ins for localStorage, for the tests. */
export function fakeStorage(initial: Record<string, string> = {}): Storage {
  const map = new Map(Object.entries(initial));
  return {
    get length() {
      return map.size;
    },
    key: (i) => [...map.keys()][i] ?? null,
    getItem: (k) => map.get(k) ?? null,
    setItem: (k, v) => void map.set(k, v),
    removeItem: (k) => void map.delete(k),
    clear: () => map.clear(),
  };
}

const blocked = () => {
  throw new Error("storage is blocked");
};
export const throwingStorage = (): Storage => ({ ...fakeStorage(), getItem: blocked, setItem: blocked });
