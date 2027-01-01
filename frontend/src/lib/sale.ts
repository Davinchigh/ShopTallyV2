/** Till helpers: basket quantities, likely cash notes, receipts and Ghana MoMo numbers. */

import type { Product } from "../api/types";
import { amount, ghs } from "./money";

/** Product id to quantity. */
export type Basket = Record<number, number>;

/** Changes a quantity by `by`, kept between zero and what is in stock. */
export function bump(basket: Basket, product: Product, by: number): Basket {
  const quantity = Math.max(0, Math.min(product.stock, (basket[product.id] ?? 0) + by));
  const next = { ...basket, [product.id]: quantity };
  if (quantity === 0) delete next[product.id];
  return next;
}

/** Drops products that are gone and trims quantities that are no longer in stock. */
export function tidy(basket: Basket, products: Product[]): Basket {
  return products.reduce<Basket>((kept, p) => {
    const quantity = Math.min(basket[p.id] ?? 0, p.stock);
    return quantity > 0 ? { ...kept, [p.id]: quantity } : kept;
  }, {});
}

const NOTES = [500, 1000, 2000, 5000, 10000, 20000];

/** What a customer is likely to hand over: the exact amount, then the next round sums in cedi notes (180 or 200 for 179). */
export function likelyCash(total: number): number[] {
  if (total <= 0) return [];
  const sums = NOTES.map((note) => Math.ceil(total / note) * note).filter((sum) => sum > total);
  return [...new Set([total, ...sums])].slice(0, 4);
}

export type Line = { name: string; quantity: number; price: number };
export type Receipt = { id: number; total: number; method: "cash" | "momo"; change: number; lines: Line[]; note?: string };

/** Receipt numbers are shown as four digits, for example 0007. */
export const receiptNo = (id: number) => String(id).padStart(4, "0");

/** A plain-text receipt the shop can send on WhatsApp. */
export function receiptText(shop: string, r: Receipt): string {
  return [
    shop || "ShopTally",
    `Receipt ${receiptNo(r.id)}`,
    "",
    ...r.lines.map((l) => `${l.quantity} × ${l.name}: ${amount(l.price * l.quantity)}`),
    "",
    `Total: ${ghs(r.total)} (${r.method === "momo" ? "MoMo" : "cash"})`,
  ].join("\n");
}

const NETWORKS: [string, string[]][] = [
  ["MTN", ["24", "25", "53", "54", "55", "59"]],
  ["Telecel", ["20", "50"]],
  ["AirtelTigo", ["26", "27", "56", "57"]],
];

/** A Ghana number as the server wants it (0241234567), or null while it is incomplete or not MoMo-able. */
export function momoNumber(raw: string): { phone: string; network: string } | null {
  let d = raw.replace(/\D/g, "");
  if (d.startsWith("233") && d.length === 12) d = "0" + d.slice(3);
  if (d.length !== 10 || !d.startsWith("0")) return null;
  const hit = NETWORKS.find(([, prefixes]) => prefixes.includes(d.slice(1, 3)));
  return hit ? { phone: d, network: hit[0] } : null;
}

/** 0241234567 as 024 123 4567. */
export const spaced = (phone: string): string => `${phone.slice(0, 3)} ${phone.slice(3, 6)} ${phone.slice(6)}`;
