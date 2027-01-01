/** A half-finished sale survives a look at another tab. It is gone after a reload, so nobody finds yesterday's basket. */

import type { Basket } from "./sale";

let held: Basket = {};

/** The basket kept while the cashier looks at another tab. */
export function heldBasket(): Basket {
  return held;
}

/** Remember the basket for the next visit to Sell in this page session. */
export function holdBasket(basket: Basket): void {
  held = basket;
}

/** Drop the held basket, for example on sign out. */
export const dropHeldSale = () => {
  held = {};
};
