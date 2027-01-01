/** The shelf behind the sign-in door: three slow rows of real stock, so the first thing you see is a shop. */

import { useEffect, useState } from "react";

const ROWS = [
  ["milo", "indomie", "geisha", "blueband", "nido", "kalyppo", "rice"],
  ["cerelac", "heinz", "alvaro", "ideal", "tombrown", "pepsodent", "oil"],
  ["belaqua", "starkist", "cocoa", "digestive", "nivea", "ginny", "bread"],
];
/** Drawn heights, so a tin stands shorter than a bottle, as on a real shelf. */
const HEIGHT: Record<string, number> = {
  milo: 0.9,
  heinz: 0.66,
  starkist: 0.43,
  geisha: 0.69,
  ideal: 0.57,
  cerelac: 0.94,
  cocoa: 1.01,
  blueband: 0.52,
  indomie: 0.54,
  nido: 0.59,
  belaqua: 0.95,
  alvaro: 0.9,
  nivea: 0.91,
  kalyppo: 0.8,
  digestive: 0.77,
  pepsodent: 0.27,
  tombrown: 0.73,
  ginny: 0.72,
  rice: 0.79,
  oil: 1.0,
  bread: 0.75,
};

const PACKS = ROWS.length * ROWS[0].length * 4;

/** Animated product shelf. Starts moving only once every pack has loaded. */
export function Shelf() {
  // The shelves start moving only once every pack has loaded: a pack arriving late would widen the row mid-slide and make it jump.
  const [loaded, setLoaded] = useState(0);
  const seen = () => setLoaded((n) => n + 1);
  useEffect(() => {
    const late = setTimeout(() => setLoaded(PACKS), 2500);
    return () => clearTimeout(late);
  }, []);
  return (
    <div className="shelf" aria-hidden="true" data-ready={loaded >= PACKS || undefined}>
      {ROWS.map((row, r) => (
        <div className="shelf-row" key={r} style={{ ["--d" as string]: `${34 + r * 8}s` }} data-way={r % 2 ? "right" : "left"}>
          <div className="shelf-track">
            {[...row, ...row, ...row, ...row].map((p, i) => (
              <img
                key={i}
                src={`/art/${p}.svg`}
                alt=""
                draggable={false}
                onLoad={seen}
                onError={seen}
                style={{ ["--h" as string]: HEIGHT[p] }}
              />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
