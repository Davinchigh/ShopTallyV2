/**
 * How products look on the Sell screen: drawn art (public/art, made for ShopTally), the size on the pack and a shelf category.
 * Only the demo shop's products are listed, by code. Anything else gets a tile that shows its name large.
 * These three belong in the products table and move there when the database gets its migrations.
 */
export type Look = { photo: string; size: string; category: string };

/** Build a look from the art file name, pack size and shelf category. */
const look = (photo: string, size: string, category: string): Look => ({ photo: `/art/${photo}.svg`, size, category });

const DEMO: Record<string, Look> = {
  "MILO-400": look("milo", "400 g", "Drinks"),
  "IDEAL-6": look("ideal", "6 × 165 g", "Dairy"),
  INDOMIE: look("indomie", "Hungry Man", "Food"),
  GEISHA: look("geisha", "425 g", "Tins"),
  CERELAC: look("cerelac", "400 g", "Baby"),
  BLUEBAND: look("blueband", "450 g", "Dairy"),
  "NIDO-23": look("nido", "23 g", "Dairy"),
  BELAQUA: look("belaqua", "750 ml", "Drinks"),
  HEINZ: look("heinz", "200 g", "Tins"),
  COCOA: look("cocoa", "400 g", "Drinks"),
  STARKIST: look("starkist", "Tin", "Tins"),
  DIGESTIVE: look("digestive", "150 g", "Snacks"),
  ALVARO: look("alvaro", "330 ml", "Drinks"),
  TOMBROWN: look("tombrown", "450 g", "Baby"),
  GINNY: look("ginny", "250 ml", "Food"),
  KALYPPO: look("kalyppo", "250 ml", "Drinks"),
  NIVEA: look("nivea", "400 ml", "Home"),
  PEPSODENT: look("pepsodent", "175 g", "Home"),
  "RICE-5": look("rice", "5 kg", "Food"),
  "OIL-1L": look("oil", "1 L", "Food"),
  BREAD: look("bread", "Loaf", "Food"),
};

const PLAIN: Record<string, string> = {};

/** Drawn look for a demo SKU, or undefined for a shop's own product. */
export const lookOf = (sku: string): Look | undefined => DEMO[sku];

/** Shelf category for a SKU, if one is known. */
export const categoryOf = (sku: string): string | undefined => DEMO[sku]?.category ?? PLAIN[sku];

/** Categories in use, in alphabetical order so a tab never moves. */
export function categories(skus: string[]): string[] {
  return [...new Set(skus.map(categoryOf).filter((c): c is string => Boolean(c)))].sort();
}
