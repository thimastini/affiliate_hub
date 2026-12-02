import { useCallback, useSyncExternalStore } from "react";
import { flushSync } from "react-dom";

export type Theme = "dark" | "light";

const listeners = new Set<() => void>();
let switches = 0;

function read(): Theme {
  return document.documentElement.classList.contains("dark") ? "dark" : "light";
}

/** Dark is the default; the choice is remembered per browser (index.html applies it before first paint). */
export function useTheme() {
  const theme = useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    read,
    () => "dark" as Theme,
  );
  const setTheme = useCallback((next: Theme) => {
    const root = document.documentElement;
    // Colors switch at once: transitions on buttons would otherwise fade them over the reveal (a flicker).
    root.classList.add("theme-switching");
    root.classList.toggle("dark", next === "dark");
    requestAnimationFrame(() => requestAnimationFrame(() => root.classList.remove("theme-switching")));
    localStorage.setItem("theme", next);
    listeners.forEach((cb) => cb());
  }, []);
  /** Switches theme; from the button, dark paints out of it as a growing circle and light pulls it back in. */
  const toggle = (from?: HTMLElement) => {
    const next: Theme = theme === "dark" ? "light" : "dark";
    if (!from || !document.startViewTransition || matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setTheme(next);
      return;
    }
    const box = from.getBoundingClientRect();
    const x = box.left + box.width / 2;
    const y = box.top + box.height / 2;
    const r = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    const root = document.documentElement;
    // The reveal runs in CSS from the first frame; started from JS it began a frame late and flashed the new theme.
    root.style.setProperty("--vt-x", `${x}px`);
    root.style.setProperty("--vt-y", `${y}px`);
    root.style.setProperty("--vt-r", `${r}px`);
    root.dataset.themeTo = next;
    const id = ++switches;
    const t = document.startViewTransition(() => flushSync(() => setTheme(next)));
    // A quick second click starts a new switch: the earlier one's cleanup must not remove the newer flag.
    const done = () => {
      if (id === switches) delete root.dataset.themeTo;
    };
    t.finished.then(done, done); // settles even when the transition is skipped
  };
  return { theme, setTheme, toggle };
}
