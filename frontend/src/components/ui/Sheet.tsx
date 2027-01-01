/** Bottom sheet. Follows the finger 1:1, can be caught mid-motion, and a flick down closes it. */

import { type ReactNode, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { calm } from "../../lib/motion";

/* Springs (damping ratio + response, as Apple describes them) */
type SpringState = { x: number; v: number; raf: number };

/** Animate a value toward `to` with a spring, calling onUpdate each frame. */
function runSpring(
  st: SpringState,
  to: number,
  opts: { response: number; damping: number },
  onUpdate: (x: number) => void,
  onDone?: () => void,
) {
  cancelAnimationFrame(st.raf);
  const k = ((2 * Math.PI) / opts.response) ** 2;
  const c = (4 * Math.PI * opts.damping) / opts.response;
  let last = performance.now();
  const step = (now: number) => {
    const dt = Math.min(0.034, (now - last) / 1000);
    last = now;
    for (let i = 0; i < 6; i++) {
      const h = dt / 6;
      st.v += (-k * (st.x - to) - c * st.v) * h;
      st.x += st.v * h;
    }
    if (Math.abs(st.v) < 1 && Math.abs(st.x - to) < 0.5) {
      st.x = to;
      st.v = 0;
      onUpdate(to);
      onDone?.();
      return;
    }
    onUpdate(st.x);
    st.raf = requestAnimationFrame(step);
  };
  st.raf = requestAnimationFrame(step);
}

/** Where a flick would land, used to decide whether to close. */
const project = (v: number, d = 0.998) => ((v / 1000) * d) / (1 - d);

/** Rubber-band overshoot when the sheet is pulled past the top. */
const rubber = (o: number, dim: number, c = 0.55) => (o * dim * c) / (dim + c * Math.abs(o));

/**
 * Bottom sheet. Follows the finger 1:1, can be caught mid-motion, and a flick down
 * closes it using the release velocity.
 */
export function Sheet({
  open,
  onClose,
  title,
  subtitle,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: ReactNode;
}) {
  const sheet = useRef<HTMLDivElement>(null);
  const scrim = useRef<HTMLDivElement>(null);
  const st = useRef<SpringState>({ x: 0, v: 0, raf: 0 });
  const [mounted, setMounted] = useState(open);
  const height = useRef(0);

  const paint = useCallback((y: number) => {
    if (!sheet.current || !scrim.current) return;
    sheet.current.style.transform = `translate3d(0, ${Math.max(y, -40)}px, 0)`;
    scrim.current.style.opacity = String(Math.max(0, Math.min(1, 1 - y / Math.max(1, height.current))));
  }, []);

  useEffect(() => {
    if (open) setMounted(true);
  }, [open]);

  useLayoutEffect(() => {
    if (!mounted || !sheet.current) return;
    height.current = sheet.current.offsetHeight;
    const s = st.current;
    if (open) {
      if (s.raf === 0 && s.x === 0) s.x = height.current; // first open starts off screen
      if (calm()) {
        s.x = 0;
        paint(0);
        return;
      }
      paint(s.x);
      runSpring(s, 0, { response: 0.36, damping: 1 }, paint);
      sheet.current.querySelector<HTMLElement>("button, input")?.focus({ preventScroll: true });
    } else {
      const done = () => {
        s.raf = 0;
        s.x = 0;
        setMounted(false);
      };
      if (calm()) {
        done();
        return;
      }
      runSpring(s, height.current, { response: 0.32, damping: 1 }, paint, done);
    }
  }, [open, mounted, paint]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  function onPointerDown(e: React.PointerEvent<HTMLDivElement>) {
    const s = st.current;
    cancelAnimationFrame(s.raf); // catch it wherever it is
    const el = e.currentTarget;
    el.setPointerCapture(e.pointerId);
    const startY = s.x,
      startClient = e.clientY;
    const hist = [{ y: e.clientY, t: e.timeStamp }];
    const move = (ev: PointerEvent) => {
      hist.push({ y: ev.clientY, t: ev.timeStamp });
      if (hist.length > 6) hist.shift();
      const raw = startY + (ev.clientY - startClient);
      s.x = raw < 0 ? -rubber(-raw, height.current) : raw;
      paint(s.x);
    };
    const up = () => {
      el.removeEventListener("pointermove", move);
      el.removeEventListener("pointerup", up);
      el.removeEventListener("pointercancel", up);
      const a = hist[0],
        b = hist[hist.length - 1];
      s.v = ((b.y - a.y) / Math.max(1, b.t - a.t)) * 1000;
      if (s.x + project(s.v) > height.current * 0.5) onClose();
      else runSpring(s, 0, { response: 0.3, damping: Math.abs(s.v) > 600 ? 0.8 : 1 }, paint);
    };
    el.addEventListener("pointermove", move);
    el.addEventListener("pointerup", up);
    el.addEventListener("pointercancel", up);
  }

  if (!mounted) return null;
  return (
    <>
      <div ref={scrim} className="scrim" onClick={onClose} />
      <div ref={sheet} className="sheet" role="dialog" aria-modal="true" aria-label={title}>
        <div className="sheet-grab" onPointerDown={onPointerDown}>
          <h2>{title}</h2>
          {subtitle && <p className="muted">{subtitle}</p>}
        </div>
        <div className="sheet-body">{children}</div>
      </div>
    </>
  );
}
