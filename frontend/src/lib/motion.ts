/** Shared motion helpers: reduced-motion check used by the till animations. */

/** True when the visitor asked the system to keep motion still. */
export const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
