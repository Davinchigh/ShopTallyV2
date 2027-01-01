/** Today: totals, low stock and the day's receipts. */

import { clock, type Filter, todayIso, useToday } from "../hooks/useToday";
import { amount, ghs } from "../lib/money";
import { Icon, useGlassThumb } from "../components/ui";

/** The Today screen. */
export default function Today({
  shopName,
  initialDay,
  sampleDay,
  onSell,
}: {
  shopName: string;
  initialDay?: string;
  sampleDay?: string;
  onSell: () => void;
}) {
  const { day, setDay, data, sales, names, filter, setFilter, error, shown, count, label } = useToday(initialDay);
  const chipsRef = useGlassThumb((["all", "momo", "cash"] as Filter[]).indexOf(filter));

  return (
    <>
      <section className="hero" aria-labelledby="today-title">
        <label className="day-pick">
          <span id="today-title" className="date">
            {label}
          </span>
          <span className="change">Change day</span>
          <input type="date" value={day} max={todayIso()} aria-label="Show another day" onChange={(e) => e.target.value && setDay(e.target.value)} />
        </label>
        {data ? (
          <>
            <h1 className="big">
              <span className="num">{amount(data.total_pesewas)}</span>
              <span>
                GHS sold in {data.sales_count} receipt{data.sales_count === 1 ? "" : "s"}
              </span>
            </h1>
            <div className="split">
              <span>
                MoMo <b>{amount(data.momo_pesewas)}</b>
              </span>
              <span>
                Cash <b>{amount(data.cash_pesewas)}</b>
              </span>
            </div>
            {sampleDay && day !== sampleDay && (
              <button className="sample-day" onClick={() => setDay(sampleDay)}>
                See the sample day, 5 November
              </button>
            )}
          </>
        ) : (
          <h1 className="big">
            <span className="num" aria-busy="true">
              {error ? "?" : "…"}
            </span>
            <span>{shopName}</span>
          </h1>
        )}
      </section>

      {error && (
        <p className="note error inset" role="alert">
          {error}
        </p>
      )}

      {data && data.low_stock.length > 0 && (
        <div className="inset notes">
          {data.low_stock.map((p) => (
            <p className="note" key={p.id}>
              <Icon name="low" size={20} />
              <span>
                <b>{p.name}:</b> {p.stock === 0 ? "out of stock" : `${p.stock} left`}, reorder at {p.reorder_level}
              </span>
            </p>
          ))}
        </div>
      )}

      <div className="chips" role="group" aria-label="Show receipts" ref={chipsRef}>
        <span className="thumb" aria-hidden="true" />
        {(["all", "momo", "cash"] as Filter[]).map((f) => (
          <button key={f} aria-pressed={filter === f} onClick={() => setFilter(f)}>
            {f === "all" ? "All" : f === "momo" ? "MoMo" : "Cash"} {sales ? count(f) : ""}
          </button>
        ))}
      </div>

      <div className="feed" aria-busy={!sales && !error}>
        {!sales && !error && (
          <>
            <div className="skeleton" />
            <div className="skeleton" />
          </>
        )}
        {sales && shown.length === 0 && (
          <div className="empty">
            <strong>{sales.length === 0 ? "No receipts yet" : "No receipts in this view"}</strong>
            {sales.length === 0 ? "Record your first sale and it shows up here." : "Try another filter."}
          </div>
        )}
        {shown.map((s) => (
          <div className="slip" key={s.id}>
            <div className="paper">
              <span className="top">
                <span className="no num">No. {String(s.id).padStart(4, "0")}</span>
                <span>
                  {clock(s.created_at)} · {s.payment_method === "momo" ? "MoMo" : "Cash"}
                </span>
              </span>
              <span className="items">
                {s.items.map((i) => `${names[i.product_id] ?? "Item"}${i.quantity > 1 ? ` × ${i.quantity}` : ""}`).join(", ")}
              </span>
              <span className="bottom">
                <span className="amt num" aria-label={ghs(s.total_pesewas)}>
                  {amount(s.total_pesewas)}
                </span>
                {s.payment_method === "momo" ? (
                  <span className="status plain">{s.momo_reference ? `Ref ${s.momo_reference}` : "Check it on Reconcile"}</span>
                ) : (
                  <span className="status plain">Cash</span>
                )}
              </span>
            </div>
          </div>
        ))}
      </div>

      <button className="btn primary cta" onClick={onSell}>
        <Icon name="plus" />
        Record a sale
      </button>
    </>
  );
}
