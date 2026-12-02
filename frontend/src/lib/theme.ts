import { useCallback, useSyncExternalStore } from "react";
import { flushSync } from "react-dom";

export type Theme = "dark" | "light";

const listeners = new Set<() => void>();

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
    document.documentElement.classList.toggle("dark", next === "dark");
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
    root.dataset.themeTo = next; // CSS puts the dark snapshot on top either way
    const t = document.startViewTransition(() => flushSync(() => setTheme(next)));
    t.ready.then(() => {
      const circle = [`circle(0px at ${x}px ${y}px)`, `circle(${r}px at ${x}px ${y}px)`];
      root.animate(
        { clipPath: next === "dark" ? circle : circle.reverse() },
        {
          duration: 650,
          easing: "cubic-bezier(0.65, 0, 0.35, 1)",
          pseudoElement: next === "dark" ? "::view-transition-new(root)" : "::view-transition-old(root)",
        },
      );
    });
    t.finished.finally(() => delete root.dataset.themeTo);
  };
  return { theme, setTheme, toggle };
}
