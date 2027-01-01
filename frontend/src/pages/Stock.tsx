/** Stock: product list, restock sheet and add-product sheet. */

import { ghs } from "../lib/money";
import { Icon, Sheet } from "../components/ui";
import { useStock } from "../hooks/useStock";

/** The Stock screen. */
export default function Stock({ onChanged }: { onChanged: (message: string) => void }) {
  const stock = useStock(onChanged);

  return (
    <>
      <section className="hero">
        <h1>Stock</h1>
        <p>
          {stock.products
            ? `${stock.products.length} products${stock.low ? `, ${stock.low} running low` : ""}. Tap one when a delivery comes in.`
            : "Loading your products"}
        </p>
      </section>

      {stock.error && (
        <p className="note error inset" role="alert">
          {stock.error}
        </p>
      )}

      <div className="section">
        <div className="list" aria-busy={!stock.products && !stock.error}>
          {!stock.products && !stock.error && (
            <>
              <div className="skeleton line" />
              <div className="skeleton line" />
              <div className="skeleton line" />
            </>
          )}
          {stock.products?.length === 0 && (
            <div className="empty">
              <strong>No products yet</strong>Add the first thing you sell.
            </div>
          )}
          {stock.products?.map((p) => (
            <button
              className="item row-btn"
              key={p.id}
              onClick={() => {
                stock.setCame(10);
                stock.setTarget(p);
              }}
            >
              <span className="grow">
                <span className="name">{p.name}</span>
                <span className="meta">
                  {p.sku} · {ghs(p.price_pesewas)}
                </span>
                {(p.low_stock || p.stock === 0) && (
                  <span className={`tag${p.stock === 0 ? " out" : ""}`}>{p.stock === 0 ? "Out of stock" : `Reorder at ${p.reorder_level}`}</span>
                )}
              </span>
              <span className={`count${p.low_stock || p.stock === 0 ? " low" : ""}`} aria-label={`${p.stock} in stock`}>
                {p.stock}
              </span>
            </button>
          ))}
        </div>
        <button className="btn dark block add-product" onClick={() => stock.setAdding(true)}>
          <Icon name="plus" />
          Add a product
        </button>
      </div>

      <Sheet
        open={stock.target !== null}
        onClose={() => stock.setTarget(null)}
        title={stock.target ? `Restock ${stock.target.name}` : ""}
        subtitle={stock.target ? `${stock.target.stock} in stock now` : undefined}
      >
        <label>
          How many came in?
          <div className="stepper big-stepper">
            <button aria-label="Ten fewer" onClick={() => stock.setCame((n) => Math.max(1, n - 10))}>
              <Icon name="minus" size={20} />
            </button>
            <input
              type="number"
              inputMode="numeric"
              min={1}
              value={stock.came}
              onChange={(e) => stock.setCame(Math.max(0, Math.floor(Number(e.target.value) || 0)))}
              aria-label="Quantity received"
            />
            <button aria-label="Ten more" onClick={() => stock.setCame((n) => n + 10)}>
              <Icon name="plus" size={20} />
            </button>
          </div>
        </label>
        <button className="btn primary block" disabled={stock.busy || stock.came <= 0} onClick={stock.restock}>
          {stock.busy ? "Saving" : `Add ${stock.came} to stock`}
        </button>
        <button className="btn quiet block" onClick={() => stock.setTarget(null)}>
          Cancel
        </button>
      </Sheet>

      <Sheet open={stock.adding} onClose={() => stock.setAdding(false)} title="Add a product" subtitle="It shows up on Sell straight away">
        <form className="form" onSubmit={stock.add}>
          <label>
            Name
            <input value={stock.form.name} onChange={stock.set("name")} required maxLength={120} placeholder="Sunflower oil 1L" />
          </label>
          <div className="form-row">
            <label>
              Code
              <input value={stock.form.sku} onChange={stock.set("sku")} required maxLength={40} autoCapitalize="characters" placeholder="OIL1L" />
            </label>
            <label>
              Price (GHS)
              <input value={stock.form.price} onChange={stock.set("price")} required inputMode="decimal" placeholder="38.00" />
            </label>
          </div>
          <div className="form-row">
            <label>
              In stock now
              <input type="number" inputMode="numeric" min={0} value={stock.form.stock} onChange={stock.set("stock")} required />
            </label>
            <label>
              Warn me at
              <input type="number" inputMode="numeric" min={0} value={stock.form.reorder} onChange={stock.set("reorder")} required />
            </label>
          </div>
          {stock.formError && (
            <p className="note error" role="alert">
              {stock.formError}
            </p>
          )}
          <button className="btn primary block" disabled={stock.busy}>
            {stock.busy ? "Saving" : "Add product"}
          </button>
        </form>
      </Sheet>
    </>
  );
}
