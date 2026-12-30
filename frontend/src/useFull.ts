import { useEffect, useState } from "react";

/** Full screen by CSS, so it also works on phones without the browser fullscreen API. Esc leaves it. */
export function useFull() {
  const [full, setFull] = useState(false);
  useEffect(() => {
    const key = (e: KeyboardEvent) => e.key === "Escape" && setFull(false);
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  return [full, setFull] as const;
}
