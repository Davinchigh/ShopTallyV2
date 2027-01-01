/** One product on the till grid. */

import type { Product } from "../../api";
import { lookOf } from "../../lib/catalogue";
import { amount, ghs } from "../../lib/money";

/** Tappable product tile. Out of stock tiles stay visible but cannot be added. */
export function Tile({ p, quantity, onAdd }: { p: Product; quantity: number; onAdd: (p: Product, tile: HTMLElement) => void }) {
  const look = lookOf(p.sku);
  const out = p.stock === 0;
  return (
    <button
      className={`tile${out ? " out" : ""}`}
      aria-disabled={out}
      onClick={(e) => !out && onAdd(p, e.currentTarget)}
      aria-label={`${p.name}, ${ghs(p.price_pesewas)}${out ? ", out of stock" : `, ${p.stock} in stock`}${quantity ? `, ${quantity} in this sale` : ""}`}
    >
      <span className="pic">{look ? <img src={look.photo} alt="" /> : <span className="plain">{p.name}</span>}</span>
      {quantity > 0 && (
        <span className="q" key={quantity}>
          {quantity}
        </span>
      )}
      {look && <span className="n">{p.name}</span>}
      <span className="m">
        <b>{amount(p.price_pesewas)}</b>
        <span className={p.low_stock || out ? "low" : undefined}>
          {out ? "Sold out" : p.low_stock ? `Only ${p.stock}` : (look?.size ?? `${p.stock} left`)}
        </span>
      </span>
    </button>
  );
}
