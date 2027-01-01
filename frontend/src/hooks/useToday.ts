/** Load a day's totals, receipts and product names for the Today screen. */

import { useEffect, useMemo, useState } from "react";
import { api, type Daily, type Product, type Sale } from "../api";

export type Filter = "all" | "momo" | "cash";

/** Today's date as YYYY-MM-DD in UTC, matching how the API stores sale times. */
export const todayIso = () => new Date().toISOString().slice(0, 10);

/** Clock time of a sale, always shown in UTC so it matches the stored stamp. */
export const clock = (iso: string) =>
  new Date(iso.endsWith("Z") ? iso : iso + "Z").toLocaleTimeString("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "UTC",
  });

/** Fetch the chosen day and keep a cash/MoMo filter over the receipts. */
export function useToday(initialDay?: string) {
  const [day, setDay] = useState(initialDay ?? todayIso());
  const [data, setData] = useState<Daily | null>(null);
  const [sales, setSales] = useState<Sale[] | null>(null);
  const [names, setNames] = useState<Record<number, string>>({});
  const [filter, setFilter] = useState<Filter>("all");
  const [error, setError] = useState("");

  useEffect(() => {
    setData(null);
    setSales(null);
    setError("");
    Promise.all([api.daily(day), api.sales(`${day}T00:00:00`, `${day}T23:59:59`), api.products()])
      .then(([d, s, p]) => {
        setData(d);
        setSales(s);
        setNames(Object.fromEntries(p.map((x: Product) => [x.id, x.name])));
      })
      .catch((e) => setError(e.message));
  }, [day]);

  const shown = useMemo(() => (sales ?? []).filter((s) => filter === "all" || s.payment_method === filter), [sales, filter]);
  const count = (f: Filter) => (sales ?? []).filter((s) => f === "all" || s.payment_method === f).length;
  const label =
    day === todayIso()
      ? "Today"
      : new Date(day + "T12:00:00").toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });

  return { day, setDay, data, sales, names, filter, setFilter, error, shown, count, label };
}
