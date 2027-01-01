/** One authored icon set, one stroke weight. */

const PATHS = {
  today: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  sell: "M3 4h2l2.4 11.2a1.5 1.5 0 0 0 1.5 1.2h8.6a1.5 1.5 0 0 0 1.5-1.1L21 8H6.2M9.5 20h.01M17.5 20h.01",
  stock: "M12 3 3.5 7.5v9L12 21l8.5-4.5v-9zM3.8 7.7l8.2 4.4 8.2-4.4M12 12.1V21",
  reconcile: "M7 7h11l-3-3M17 17H6l3 3",
  plus: "M12 5v14M5 12h14",
  minus: "M5 12h14",
  tick: "m5 12.5 4.5 4.5L19 7.5",
  alert: "M12 4 2.8 19.5h18.4zM12 10v4.2M12 17.2v.1",
  low: "M12 3 3.5 7.5v9L12 21l8.5-4.5v-9zM12 9v4M12 16v.1",
  upload: "M12 16V4M7 9l5-5 5 5M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3",
  copy: "M9 3h6M6 6h12v15l-2-1.5-2 1.5-2-1.5-2 1.5-2-1.5L6 21z",
  search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4",
  out: "M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l5-5-5-5M15 12H3",
  phone: "M8 2.5h8a1.5 1.5 0 0 1 1.5 1.5v16a1.5 1.5 0 0 1-1.5 1.5H8A1.5 1.5 0 0 1 6.5 20V4A1.5 1.5 0 0 1 8 2.5zM11 18.5h2",
};
export type IconName = keyof typeof PATHS;

/** Draw a named icon. Hidden from screen readers; the parent control carries the label. */
export function Icon({ name, size = 22 }: { name: IconName; size?: number }) {
  return (
    <svg className="icon" width={size} height={size} viewBox="0 0 24 24" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}
