/** The tapped photo travels to the sale, so it is clear where the item went. */

import { calm } from "../../lib/motion";

/** Animate a clone of `from` toward `to`. No-op when motion is reduced or either node is missing. */
export function fly(from: Element | null, to: Element | null) {
  if (!from || !to || calm()) return;
  const a = from.getBoundingClientRect(),
    b = to.getBoundingClientRect();
  const ghost = from.cloneNode(true) as HTMLElement;
  Object.assign(ghost.style, {
    position: "fixed",
    left: `${a.left}px`,
    top: `${a.top}px`,
    width: `${a.width}px`,
    height: `${a.height}px`,
    margin: "0",
    zIndex: "70",
    pointerEvents: "none",
  });
  ghost.setAttribute("aria-hidden", "true");
  document.body.append(ghost);
  const dx = b.left + b.width / 2 - a.left - a.width / 2,
    dy = b.top + Math.min(b.height / 2, 130) - a.top - a.height / 2;
  ghost
    .animate(
      [
        { transform: "none" },
        { transform: `translate(${dx * 0.5}px, ${dy * 0.5 - 60}px) scale(.6)`, offset: 0.55 },
        { transform: `translate(${dx}px, ${dy}px) scale(.16)`, opacity: 0.3 },
      ],
      { duration: 400, easing: "cubic-bezier(.3,.7,.2,1)" },
    )
    .finished.catch(() => {})
    .finally(() => ghost.remove());
}
