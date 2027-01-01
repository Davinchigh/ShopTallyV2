/** ShopTally mark and wordmark. */

import { useState } from "react";

/** The ShopTally mark: four tally strokes and a slash. With `intro`, it is counted in and the name follows. */
export function Logo({ intro = false }: { intro?: boolean }) {
  return (
    <span className={`brand${intro ? " intro" : ""}`} aria-label="ShopTally">
      <span className="tally" aria-hidden="true">
        <svg viewBox="0 0 30 30">
          {[5, 10.5, 16, 21.5].map((x, n) => (
            <line key={n} x1={x} y1={5} x2={x} y2={25} style={{ ["--n" as string]: n }} />
          ))}
          <line className="slash" x1={2} y1={21} x2={27} y2={9} style={{ ["--n" as string]: 4 }} />
        </svg>
      </span>
      <span className="word" aria-hidden="true">
        {[..."ShopTally"].map((c, i) => (
          <span key={i} style={{ ["--c" as string]: i }}>
            {c}
          </span>
        ))}
      </span>
    </span>
  );
}

/** The tally mark by itself. It draws stroke by stroke unless `still`. */
export function TallyMark({ still = false }: { still?: boolean }) {
  const strokes = [5, 10.5, 16, 21.5].map((x, n) => (
    <line key={n} x1={x} y1={5} x2={x} y2={25} style={{ ["--n" as string]: n }} />
  ));
  const slash = <line className="slash" x1={2} y1={21} x2={27} y2={9} style={{ ["--n" as string]: 4 }} />;
  return still ? (
    <span className="tally" aria-hidden="true">
      <svg viewBox="0 0 30 30">
        {strokes}
        {slash}
      </svg>
    </span>
  ) : (
    <svg className="drawn" viewBox="0 0 30 30" aria-hidden="true">
      {strokes}
      {slash}
    </svg>
  );
}

/** Play the logo intro once per browser session, not on every screen. */
export function useIntroOnce(key = "shoptally.intro") {
  const [play] = useState(() => {
    try {
      if (sessionStorage.getItem(key)) return false;
      sessionStorage.setItem(key, "1");
      return true;
    } catch {
      return true;
    }
  });
  return play;
}
