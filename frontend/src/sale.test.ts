/** Basket, cash notes, receipts, catalogue looks and MoMo numbers. */

import { describe, expect, it } from "vitest";
import type { Product } from "./api";
import { categories, categoryOf, lookOf } from "./lib/catalogue";
import { bump, likelyCash, momoNumber, receiptText, spaced, tidy } from "./lib/sale";

const product = (id: number, stock: number): Product => ({
  id,
  name: `P${id}`,
  sku: `P${id}`,
  price_pesewas: 100,
  stock,
  reorder_level: 1,
  low_stock: false,
});

describe("basket", () => {
  it("never sells more than is in stock, or less than nothing", () => {
    const p = product(1, 2);
    expect(bump({ 1: 2 }, p, 1)).toEqual({ 1: 2 });
    expect(bump({}, p, -1)).toEqual({});
  });

  it("forgets a product when its quantity reaches zero", () => {
    expect(bump({ 1: 1, 2: 3 }, product(1, 5), -1)).toEqual({ 2: 3 });
  });

  it("trims to current stock and drops products that are gone", () => {
    expect(tidy({ 1: 5, 2: 1, 9: 4 }, [product(1, 3), product(2, 0)])).toEqual({ 1: 3 });
  });
});

describe("likely cash", () => {
  it("offers the exact amount, then the notes that cover it", () => {
    expect(likelyCash(1800)).toEqual([1800, 2000, 5000, 10000]);
  });

  it("does not repeat a total that is already a note", () => {
    expect(likelyCash(2000)).toEqual([2000, 5000, 10000, 20000]);
  });

  it("offers round sums that take more than one note", () => {
    expect(likelyCash(17900)).toEqual([17900, 18000, 20000]);
    expect(likelyCash(20500)).toEqual([20500, 21000, 22000, 25000]);
    expect(likelyCash(40000)).toEqual([40000]);
  });

  it("offers nothing for an empty sale", () => {
    expect(likelyCash(0)).toEqual([]);
  });
});

describe("receipt", () => {
  it("lists each line and the total in cedis", () => {
    const text = receiptText("Auntie Ama's", {
      id: 7,
      total: 9400,
      method: "momo",
      change: 0,
      lines: [
        { name: "Milo", quantity: 2, price: 4500 },
        { name: "Kalyppo", quantity: 1, price: 400 },
      ],
    });
    expect(text).toContain("Receipt 0007");
    expect(text).toContain("2 × Milo: 90.00");
    expect(text).toContain("Total: GHS 94.00 (MoMo)");
  });
});

describe("catalogue", () => {
  it("gives a shop's own products no borrowed photo", () => {
    expect(lookOf("SOMETHING-ELSE")).toBeUndefined();
    expect(categoryOf("SOMETHING-ELSE")).toBeUndefined();
  });

  it("lists each category once, in order", () => {
    expect(categories(["MILO-400", "BELAQUA", "HEINZ", "NOPE"])).toEqual(["Drinks", "Tins"]);
  });
});

describe("MoMo number", () => {
  it("reads local and international forms and names the network", () => {
    expect(momoNumber("024 123 4567")).toEqual({ phone: "0241234567", network: "MTN" });
    expect(momoNumber("+233 20 123 4567")).toEqual({ phone: "0201234567", network: "Telecel" });
    expect(momoNumber("0561234567")).toEqual({ phone: "0561234567", network: "AirtelTigo" });
  });

  it("waits for a whole number it can charge", () => {
    expect(momoNumber("024 123")).toBeNull();
    expect(momoNumber("0311234567")).toBeNull();
  });

  it("spaces a number for reading aloud", () => {
    expect(spaced("0241234567")).toBe("024 123 4567");
  });
});
