/** Hash routing for Today, Sell, Stock, Reconcile and the privacy page. */

import { useEffect, useState } from "react";

export type Tab = "today" | "sell" | "stock" | "reconcile";
export const LABELS: Record<Tab, string> = { today: "Today", sell: "Sell", stock: "Stock", reconcile: "Reconcile" };
export type Route = Tab | "privacy";

/** Read the current hash, defaulting to Today. */
export function routeFromHash(): Route {
  const h = window.location.hash.replace("#", "");
  return h === "privacy" || h in LABELS ? (h as Route) : "today";
}

/** Keep React state in step with the address bar hash. */
export function useHashRoute() {
  const [route, setRoute] = useState<Route>(routeFromHash);
  useEffect(() => {
    const onHash = () => {
      setRoute(routeFromHash());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  return route;
}
