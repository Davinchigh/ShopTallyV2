/** Calm, short confirmations after a restock or a new product. */

import { useCallback, useRef, useState } from "react";

/** Returns the toast node and a function that shows a message for a couple of seconds. */
export function useToast() {
  const [msg, setMsg] = useState("");
  const [on, setOn] = useState(false);
  const timer = useRef<number>(0);
  const frame = useRef<number>(0);
  const show = useCallback((text: string) => {
    setMsg(text);
    cancelAnimationFrame(frame.current);
    window.clearTimeout(timer.current);
    // The countdown starts once the message is on screen. A hidden tab holds back frames but not timers,
    // so a timer started earlier could finish first and leave the message up for good.
    frame.current = requestAnimationFrame(() => {
      setOn(true);
      timer.current = window.setTimeout(() => setOn(false), 2600);
    });
  }, []);
  const node = (
    <div className={`toast${on ? " on" : ""}`} role="status" aria-live="polite">
      {msg}
    </div>
  );
  return [node, show] as const;
}
