/** Search, category tabs and the product tiles on the till. */

import type { RefObject } from "react";
import type { Product } from "../../api";
import type { Basket } from "../../lib/sale";
import { Icon } from "../ui";
import { Tile } from "./ProductTile";

/** Left-hand till: find a product and tap it into the sale. */
export function ProductGrid({
  products,
  basket,
  shown,
  tabs,
  category,
  query,
  words,
  loadError,
  isDemo,
  narrow,
  search,
  onQuery,
  onCategory,
  onAdd,
  onRetry,
  inert,
}: {
  products: Product[] | null;
  basket: Basket;
  shown: Product[];
  tabs: string[];
  category: string;
  query: string;
  words: string;
  loadError: string;
  isDemo: boolean;
  narrow: boolean;
  search: RefObject<HTMLInputElement | null>;
  onQuery: (q: string) => void;
  onCategory: (c: string) => void;
  onAdd: (p: Product, tile: HTMLElement) => void;
  onRetry: () => void;
  inert?: boolean;
}) {
  return (
    <div className="goods" inert={inert}>
      <h1 className="visually-hidden">Sell</h1>
      <label className="find">
        <Icon name="search" />
        <span className="visually-hidden">Find a product</span>
        <input
          ref={search}
          type="search"
          placeholder="Find a product"
          value={query}
          onChange={(e) => onQuery(e.target.value)}
          enterKeyHint="search"
          autoComplete="off"
        />
        {!narrow && <kbd aria-hidden="true">/</kbd>}
      </label>
      {tabs.length > 2 && (
        <div className="cats" role="group" aria-label="Show a category">
          {tabs.map((c) => (
            <button
              key={c}
              aria-pressed={!words && category === c}
              onClick={() => {
                onCategory(c);
                onQuery("");
              }}
            >
              {c}
            </button>
          ))}
        </div>
      )}
      <div className="tiles" aria-busy={!products && !loadError}>
        {!products &&
          !loadError &&
          Array.from({ length: 10 }, (_, i) => (
            <div className="tile ghost" key={i} aria-hidden="true">
              <span className="pic" />
            </div>
          ))}
        {loadError && (
          <div className="blank" role="alert">
            <strong>Your products didn't load</strong>
            <p>{loadError}</p>
            <button className="btn dark" onClick={onRetry}>
              Try again
            </button>
          </div>
        )}
        {products?.length === 0 && (
          <div className="blank">
            <strong>Nothing to sell yet</strong>
            <p>Add your first product, then it appears here.</p>
            <a className="btn dark" href="#stock">
              Add a product
            </a>
          </div>
        )}
        {products && products.length > 0 && shown.length === 0 && (
          <div className="blank">
            <strong>Nothing matches “{query}”</strong>
            <p>Check the spelling, or search by its code.</p>
            <button className="btn quiet" onClick={() => onQuery("")}>
              Show everything
            </button>
          </div>
        )}
        {shown.map((p) => (
          <Tile key={p.id} p={p} quantity={basket[p.id] ?? 0} onAdd={onAdd} />
        ))}
        {products && products.length > 0 && (
          <p className="small">
            {isDemo && "Demo shop: made-up prices and sales. "}
            <a href="#privacy">{isDemo ? "Your data and product pictures" : "How ShopTally uses your data"}</a>
          </p>
        )}
      </div>
    </div>
  );
}
