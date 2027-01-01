/** True on a phone-width screen, where the till sale sits in a slide-up panel. */

import { useEffect, useState } from "react";

/** Watch the 760px breakpoint used by the till layout. */
export function useNarrow() {
  const [query] = useState(() => window.matchMedia("(max-width: 760px)"));
  const [narrow, setNarrow] = useState(query.matches);
  useEffect(() => {
    const on = () => setNarrow(query.matches);
    query.addEventListener("change", on);
    return () => query.removeEventListener("change", on);
  }, [query]);
  return narrow;
}
