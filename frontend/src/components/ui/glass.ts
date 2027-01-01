/** Glass thumb that slides to the active option on a spring and stretches a little with speed. */

import { useEffect, useLayoutEffect, useRef } from "react";
import { calm } from "../../lib/motion";

/**
 * Put <span className="thumb" /> as the first child of the container and pass the active index.
 * Returns a ref to attach to that container.
 */
export function useGlassThumb(active: number) {
  const ref = useRef<HTMLDivElement>(null);
  const st = useRef({ x: 0, w: 0, v: 0, raf: 0, ready: false });
  useLayoutEffect(() => {
    const box = ref.current;
    const thumb = box?.querySelector<HTMLElement>(":scope > .thumb");
    const items = box ? [...box.querySelectorAll<HTMLElement>(":scope > button")] : [];
    const target = items[active];
    if (!box || !thumb || !target) return;
    const s = st.current;
    const tx = target.offsetLeft,
      tw = target.offsetWidth;
    const set = (x: number, w: number, v: number) => {
      const stretch = 1 + Math.min(0.18, Math.abs(v) / 4500);
      const squash = 1 - Math.min(0.08, Math.abs(v) / 9000);
      thumb.style.width = `${w}px`;
      thumb.style.transform = `translateX(${x}px) scale(${stretch}, ${squash})`;
    };
    cancelAnimationFrame(s.raf);
    if (!s.ready || calm()) {
      s.x = tx;
      s.w = tw;
      s.v = 0;
      s.ready = true;
      set(tx, tw, 0);
      return;
    }
    const k = ((2 * Math.PI) / 0.32) ** 2,
      c = (4 * Math.PI * 0.82) / 0.32;
    let last = performance.now();
    const step = (now: number) => {
      const dt = Math.min(0.034, (now - last) / 1000);
      last = now;
      for (let i = 0; i < 6; i++) {
        const h = dt / 6;
        s.v += (-k * (s.x - tx) - c * s.v) * h;
        s.x += s.v * h;
      }
      s.w += (tw - s.w) * Math.min(1, dt * 18);
      if (Math.abs(s.v) < 2 && Math.abs(s.x - tx) < 0.5) {
        s.x = tx;
        s.w = tw;
        s.v = 0;
        set(tx, tw, 0);
        return;
      }
      set(s.x, s.w, s.v);
      s.raf = requestAnimationFrame(step);
    };
    s.raf = requestAnimationFrame(step);
  });
  useEffect(() => {
    const onResize = () => {
      st.current.ready = false;
    };
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);
  return ref;
}
