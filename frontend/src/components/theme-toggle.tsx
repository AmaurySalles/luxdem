"use client";

import { Moon, Sun } from "lucide-react";
import { useSyncExternalStore } from "react";

type Theme = "light" | "dark";

const STORAGE_KEY = "luxdem-theme";

/**
 * Runs in <head> before the page paints, so a dark-theme visitor never sees a white flash.
 * Uses the saved choice, else the system preference.
 */
export const THEME_INIT_SCRIPT = `(function(){try{var t=localStorage.getItem("${STORAGE_KEY}");if(t!=="light"&&t!=="dark"){t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"}document.documentElement.classList.toggle("dark",t==="dark")}catch(e){}})()`;

function subscribe(onChange: () => void) {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
  return () => observer.disconnect();
}

const readTheme = (): Theme => (document.documentElement.classList.contains("dark") ? "dark" : "light");

/** Switches between the light and dark themes and remembers the choice in localStorage. */
export function ThemeToggle() {
  // On the server the theme is unknown (null): the button keeps its space and shows no icon yet.
  const theme = useSyncExternalStore(subscribe, readTheme, () => null);

  function toggle() {
    const next: Theme = theme === "dark" ? "light" : "dark";
    document.documentElement.classList.toggle("dark", next === "dark");
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Private mode: the choice lasts for this page only.
    }
  }
  const label =
    theme === "dark" ? "Passer au thème clair" : "Passer au thème sombre";
  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={label}
      title={label}
      className="inline-flex size-11 cursor-pointer items-center justify-center rounded-lg text-ink hover:bg-soft"
    >
      {theme === "dark" ? (
        <Sun aria-hidden className="size-5" />
      ) : theme === "light" ? (
        <Moon aria-hidden className="size-5" />
      ) : (
        <span className="size-5" />
      )}
    </button>
  );
}
