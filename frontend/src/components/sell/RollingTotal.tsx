/** A total that rolls to its new value, so the change is noticed. */

import { useLayoutEffect, useRef } from "react";
import { amount } from "../../lib/money";
import { calm } from "../../lib/motion";

/** Show pesewas as a rolling figure. The accessible total is rendered beside this by the parent. */
export function Rolling({ value }: { value: number }) {
  const el = useRef<HTMLElement>(null);
  const shown = useRef(value);
  useLayoutEffect(() => {
    const from = shown.current;
    const paint = (v: number) => {
      shown.current = v;
      if (el.current) el.current.textContent = amount(v);
    };
    if (from === value || calm()) return paint(value);
    let raf = 0;
    const start = performance.now();
    const step = (now: number) => {
      const k = Math.min(1, Math.max(0, now - start) / 260);
      paint(k === 1 ? value : Math.round(from + (value - from) * (1 - (1 - k) ** 3)));
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [value]);
  return (
    <strong ref={el} aria-hidden="true">
      {amount(shown.current)}
    </strong>
  );
}
