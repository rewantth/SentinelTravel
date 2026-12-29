import { useEffect, useState } from "react";

/**
 * State that persists to localStorage under `key`. Falls back to `initialValue`
 * when storage is empty or unavailable (for example in private browsing).
 */
export function useLocalStorage(key, initialValue) {
  const [value, setValue] = useState(() => {
    try {
      const raw = window.localStorage.getItem(key);
      return raw === null ? initialValue : JSON.parse(raw);
    } catch {
      return initialValue;
    }
  });

  useEffect(() => {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch {
      /* storage full or blocked; keep working from memory */
    }
  }, [key, value]);

  return [value, setValue];
}
