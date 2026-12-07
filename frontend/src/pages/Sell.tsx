import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { api, type Payment, type Product } from "../api";
import { categories, categoryOf, lookOf } from "../catalogue";
import { amount, cartTotal, ghs } from "../money";
import { type Basket, bump, likelyCash, momoNumber, type Receipt, receiptNo, receiptText, spaced, tidy } from "../sale";
import { Icon, TallyMark, useGlassThumb } from "../ui";

// A half-finished sale survives a look at another tab. It is gone after a reload, so nobody finds yesterday's basket.
let held: Basket = {};
export const dropHeldSale = () => { held = {}; };

const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function useNarrow() {
  const [query] = useState(() => window.matchMedia("(max-width: 760px)"));
  const [narrow, setNarrow] = useState(query.matches);
  useEffect(() => {
    const on = () => setNarrow(query.matches);
    query.addEventListener("change", on);
    return () => query.removeEventListener("change", on);
  }, [query]);
  return narrow;
}

/** The tapped photo travels to the sale, so it is clear where the item went. */
function fly(from: Element | null, to: Element | null) {
  if (!from || !to || calm()) return;
  const a = from.getBoundingClientRect(), b = to.getBoundingClientRect();
  const ghost = from.cloneNode(true) as HTMLElement;
  Object.assign(ghost.style, { position: "fixed", left: `${a.left}px`, top: `${a.top}px`, width: `${a.width}px`, height: `${a.height}px`, margin: "0", zIndex: "70", pointerEvents: "none" });
  ghost.setAttribute("aria-hidden", "true");
  document.body.append(ghost);
  const dx = b.left + b.width / 2 - a.left - a.width / 2, dy = b.top + Math.min(b.height / 2, 130) - a.top - a.height / 2;
  ghost.animate(
    [{ transform: "none" }, { transform: `translate(${dx * 0.5}px, ${dy * 0.5 - 60}px) scale(.6)`, offset: 0.55 }, { transform: `translate(${dx}px, ${dy}px) scale(.16)`, opacity: 0.3 }],
    { duration: 400, easing: "cubic-bezier(.3,.7,.2,1)" },
  ).finished.catch(() => {}).finally(() => ghost.remove());
}

/** A total that rolls to its new value, so the change is noticed. */
function Rolling({ value }: { value: number }) {
  const el = useRef<HTMLElement>(null);
  const shown = useRef(value);
  useLayoutEffect(() => {
    const from = shown.current;
    const paint = (v: number) => { shown.current = v; if (el.current) el.current.textContent = amount(v); };
    if (from === value || calm()) return paint(value);
    let raf = 0;
    const start = performance.now();
    const step = (now: number) => {
      const k = Math.min(1, Math.max(0, now - start) / 260);
      paint(k === 1 ? value : Math.round(from + (value - from) * (1 - (1 - k) ** 3)));
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [value]);
  return <strong ref={el} aria-hidden="true">{amount(shown.current)}</strong>;
}

function Tile({ p, quantity, onAdd }: { p: Product; quantity: number; onAdd: (p: Product, tile: HTMLElement) => void }) {
  const look = lookOf(p.sku);
  const out = p.stock === 0;
  return (
    <button className={`tile${out ? " out" : ""}`} aria-disabled={out} onClick={(e) => !out && onAdd(p, e.currentTarget)}
      aria-label={`${p.name}, ${ghs(p.price_pesewas)}${out ? ", out of stock" : `, ${p.stock} in stock`}${quantity ? `, ${quantity} in this sale` : ""}`}>
      <span className="pic">{look ? <img src={look.photo} alt="" /> : <span className="plain">{p.name}</span>}</span>
      {quantity > 0 && <span className="q" key={quantity}>{quantity}</span>}
      {look && <span className="n">{p.name}</span>}
      <span className="m"><b>{amount(p.price_pesewas)}</b><span className={p.low_stock || out ? "low" : undefined}>{out ? "Sold out" : p.low_stock ? `Only ${p.stock}` : look?.size ?? `${p.stock} left`}</span></span>
    </button>
  );
}

export default function Sell({ shopName, isDemo, onSold }: { shopName: string; isDemo: boolean; onSold: () => void }) {
  const [products, setProducts] = useState<Product[] | null>(null);
  const [basket, setBasket] = useState<Basket>(held);
  const [category, setCategory] = useState("All");
  const [query, setQuery] = useState("");
  const [method, setMethod] = useState<"cash" | "momo">("momo");
  const [given, setGiven] = useState<number | null>(null);
  const [reference, setReference] = useState("");
  const [showRef, setShowRef] = useState(false);
  // MoMo: by default the till sends the customer a prompt; "manual" is for money they already sent to the shop's number.
  const [phone, setPhone] = useState("");
  const [manual, setManual] = useState(false);
  const [payment, setPayment] = useState<Payment | null>(null);
  const [code, setCode] = useState("");
  const promptLines = useRef<Receipt["lines"]>([]);
  const [error, setError] = useState("");
  const [loadError, setLoadError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [open, setOpen] = useState(false);
  const narrow = useNarrow();
  const panel = useRef<HTMLElement>(null);
  const tray = useRef<HTMLButtonElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const segRef = useGlassThumb(method === "momo" ? 0 : 1);

  const load = useCallback(() => {
    setLoadError("");
    return api.products().then((list) => { setProducts(list); setBasket((b) => tidy(b, list)); }).catch((e) => setLoadError(e.message));
  }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { held = basket; }, [basket]);
  useEffect(() => { if (open) heading.current?.focus({ preventScroll: true }); else if (narrow) tray.current?.focus({ preventScroll: true }); }, [open, narrow]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = e.target instanceof HTMLInputElement;
      if (e.key === "/" && !typing) { e.preventDefault(); search.current?.focus(); }
      if (e.key === "Escape") { if (typing) (e.target as HTMLInputElement).blur(); setOpen(false); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const lines = useMemo(
    () => Object.entries(basket).flatMap(([id, quantity]) => { const p = products?.find((x) => x.id === Number(id)); return p ? [{ p, quantity }] : []; }),
    [products, basket],
  );
  const total = cartTotal(lines.map(({ p, quantity }) => ({ productId: p.id, quantity, price: p.price_pesewas })));
  const items = lines.reduce((n, l) => n + l.quantity, 0);
  const tabs = useMemo(() => ["All", ...categories((products ?? []).map((p) => p.sku))], [products]);
  const words = query.toLowerCase().trim();
  const shown = (products ?? []).filter((p) => (words ? `${p.name} ${p.sku} ${categoryOf(p.sku) ?? ""}`.toLowerCase().includes(words) : category === "All" || categoryOf(p.sku) === category));

  // A change to the sale makes the cash already counted out of date.
  useEffect(() => { setGiven(null); }, [total]);

  function change(p: Product, by: number) {
    setReceipt(null);
    setError("");
    setNotice(by > 0 && (basket[p.id] ?? 0) >= p.stock ? `Only ${p.stock} ${p.name} in stock.` : "");
    setBasket((b) => bump(b, p, by));
  }

  function add(p: Product, tile: HTMLElement) {
    if ((basket[p.id] ?? 0) < p.stock) fly(tile.querySelector(".pic > *"), narrow ? tray.current : panel.current);
    change(p, 1);
  }

  const momo = momoNumber(phone);
  const prompting = method === "momo" && !manual;

  // While a prompt is out, ask the server every few seconds whether the money has landed.
  useEffect(() => {
    if (payment?.status !== "pending") return;
    let gone = false;
    const timer = setTimeout(() => {
      api.payment(payment.reference).then((p) => { if (!gone) settle(p); }).catch(() => { if (!gone) setPayment({ ...payment }); });
    }, 2500);
    return () => { gone = true; clearTimeout(timer); };
  }, [payment]); // eslint-disable-line react-hooks/exhaustive-deps

  function settle(p: Payment) {
    if (p.status !== "paid" || p.sale_id === null) { setPayment(p); return; }
    setReceipt({
      id: p.sale_id, total: p.sale_total_pesewas ?? p.amount_pesewas, method: "momo", change: 0, lines: promptLines.current,
      note: `${p.network} ${spaced(p.phone)} approved it.${p.message && p.message !== "Paid" ? ` ${p.message.replace(/^Paid\. /, "")}` : ""}`,
    });
    setPayment(null);
    setBasket({});
    setPhone("");
    setCode("");
    onSold();
    load();
  }

  async function sendPrompt() {
    if (!momo) return;
    setBusy(true);
    setError("");
    promptLines.current = lines.map(({ p, quantity }) => ({ name: p.name, quantity, price: p.price_pesewas }));
    try {
      settle(await api.prompt(lines.map(({ p, quantity }) => ({ product_id: p.id, quantity })), momo.phone));
    } catch (e) {
      setError((e as Error).message);
      load();
    } finally {
      setBusy(false);
    }
  }

  async function sendCode() {
    if (!payment) return;
    setBusy(true);
    try { settle(await api.sendCode(payment.reference, code.trim())); setCode(""); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }

  async function stopWaiting() {
    if (!payment) return;
    const p = await api.cancelPrompt(payment.reference).catch(() => null);
    if (p?.status === "paid") settle(p); else setPayment(null);
  }

  function next() {
    setReceipt(null);
    setOpen(false);
  }

  async function record() {
    setBusy(true);
    setError("");
    try {
      const sale = await api.sell({
        items: lines.map(({ p, quantity }) => ({ product_id: p.id, quantity })),
        payment_method: method,
        momo_reference: method === "momo" && reference.trim() ? reference.trim() : undefined,
      });
      setReceipt({
        id: sale.id, total: sale.total_pesewas, method, change: method === "cash" && given ? given - sale.total_pesewas : 0,
        lines: lines.map(({ p, quantity }) => ({ name: p.name, quantity, price: p.price_pesewas })),
      });
      setBasket({});
      setReference("");
      setShowRef(false);
      onSold();
      load();
    } catch (e) {
      setError((e as Error).message);
      load(); // stock may have changed at another till
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="goods" inert={(narrow && open) || payment !== null}>
        <h1 className="visually-hidden">Sell</h1>
        <label className="find">
          <Icon name="search" />
          <span className="visually-hidden">Find a product</span>
          <input ref={search} type="search" placeholder="Find a product" value={query} onChange={(e) => setQuery(e.target.value)} enterKeyHint="search" autoComplete="off" />
          {!narrow && <kbd aria-hidden="true">/</kbd>}
        </label>
        {tabs.length > 2 && (
          <div className="cats" role="group" aria-label="Show a category">
            {tabs.map((c) => <button key={c} aria-pressed={!words && category === c} onClick={() => { setCategory(c); setQuery(""); }}>{c}</button>)}
          </div>
        )}
        <div className="tiles" aria-busy={!products && !loadError}>
          {!products && !loadError && Array.from({ length: 10 }, (_, i) => <div className="tile ghost" key={i} aria-hidden="true"><span className="pic" /></div>)}
          {loadError && <div className="blank" role="alert"><strong>Your products didn't load</strong><p>{loadError}</p><button className="btn dark" onClick={load}>Try again</button></div>}
          {products?.length === 0 && <div className="blank"><strong>Nothing to sell yet</strong><p>Add your first product, then it appears here.</p><a className="btn dark" href="#stock">Add a product</a></div>}
          {products && products.length > 0 && shown.length === 0 && <div className="blank"><strong>Nothing matches “{query}”</strong><p>Check the spelling, or search by its code.</p><button className="btn quiet" onClick={() => setQuery("")}>Show everything</button></div>}
          {shown.map((p) => <Tile key={p.id} p={p} quantity={basket[p.id] ?? 0} onAdd={add} />)}
          {products && products.length > 0 && (
            <p className="small">{isDemo && "Demo shop: made-up prices and sales. "}<a href="#privacy">{isDemo ? "Your data and product pictures" : "How ShopTally uses your data"}</a></p>
          )}
        </div>
      </div>

      {narrow && !open && items > 0 && (
        <button className="tray" ref={tray} onClick={() => setOpen(true)}><span>{items} item{items === 1 ? "" : "s"}</span><span>{ghs(total)}</span></button>
      )}
      {narrow && <div className={`dim${open ? " on" : ""}`} onClick={() => setOpen(false)} aria-hidden="true" />}

      <section className={`money${open ? " open" : ""}`} ref={panel} aria-label="This sale" inert={narrow && !open}>
        {receipt ? (
          <div className="saved">
            <div role="status">
              <TallyMark />
              <p>Receipt {receiptNo(receipt.id)}, {receipt.method === "momo" ? "MoMo" : "cash"}</p>
              <strong className="sum-done">{ghs(receipt.total)}</strong>
              <p className={receipt.change > 0 ? "give" : undefined}>{receipt.change > 0 ? `Give ${ghs(receipt.change)} change.` : receipt.note ?? "Saved. Your stock is up to date."}</p>
            </div>
            <a className="share" href={`https://wa.me/?text=${encodeURIComponent(receiptText(shopName, receipt))}`} target="_blank" rel="noopener noreferrer">Send the receipt on WhatsApp</a>
            <button className="charge" onClick={next} autoFocus>Next customer</button>
          </div>
        ) : payment ? (
          <Waiting payment={payment} code={code} busy={busy} error={error} onCode={setCode} onSendCode={sendCode} onStop={stopWaiting}
            onRetry={() => { setPayment(null); setError(""); }} />
        ) : (
          <>
            <div className="money-top">
              <h2 ref={heading} tabIndex={-1}>This sale</h2>
              {items > 0 && <button onClick={() => { setBasket({}); setNotice(""); setOpen(false); }}>Clear</button>}
              {narrow && <button onClick={() => setOpen(false)}>Add more</button>}
            </div>
            {items === 0 ? (
              <p className="start">Tap a product to start. The sale builds up here.</p>
            ) : (
              <ul className="lines">
                {[...lines].reverse().map(({ p, quantity }) => (
                  <li key={p.id}>
                    <span className="thumbnail">{lookOf(p.sku) ? <img src={lookOf(p.sku)!.photo} alt="" /> : <span aria-hidden="true">{p.name.slice(0, 1)}</span>}</span>
                    <span className="what">{p.name}<small>{amount(p.price_pesewas * quantity)}</small></span>
                    <span className="step">
                      <button aria-label={`One less ${p.name}`} onClick={() => change(p, -1)}><Icon name="minus" size={18} /></button>
                      <output aria-label={`${p.name} quantity`}>{quantity}</output>
                      <button aria-label={`One more ${p.name}`} onClick={() => change(p, 1)} aria-disabled={quantity >= p.stock}><Icon name="plus" size={18} /></button>
                    </span>
                  </li>
                ))}
              </ul>
            )}
            <div className="pay-area">
              <p className="notice" role="status">{notice}</p>
              {error && <p className="problem" role="alert">{error}</p>}
              <div className="seg" role="group" aria-label="How they paid" ref={segRef}>
                <span className="thumb" aria-hidden="true" />
                <button aria-pressed={method === "momo"} onClick={() => setMethod("momo")}>MoMo</button>
                <button aria-pressed={method === "cash"} onClick={() => setMethod("cash")}>Cash</button>
              </div>
              {items > 0 && prompting && (
                <div className="momo-to">
                  <label className="ref">Customer's MoMo number
                    <span className="phone-field">
                      <input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder={isDemo ? "Any made-up number" : "024 123 4567"} type="tel" inputMode="tel" autoComplete="off" />
                      {momo && <span className="net" data-net={momo.network}>{momo.network}</span>}
                    </span>
                  </label>
                  <button className="add-ref" onClick={() => setManual(true)}>They already sent it to your number</button>
                </div>
              )}
              {items > 0 && method === "momo" && manual && <button className="add-ref" onClick={() => { setManual(false); setShowRef(false); }}>Send them a prompt instead</button>}
              {items > 0 && method === "momo" && manual && (showRef ? (
                <label className="ref">MoMo transaction ID
                  <input value={reference} onChange={(e) => setReference(e.target.value)} placeholder="MP261105.0812.A1" autoCapitalize="characters" autoCorrect="off" spellCheck={false} autoFocus />
                </label>
              ) : <button className="add-ref" onClick={() => setShowRef(true)}>Add the transaction ID, if you have it</button>)}
              {items > 0 && method === "cash" && (
                <div>
                  <div className="notes-given" role="group" aria-label="Cash they gave you">
                    {likelyCash(total).map((n) => <button key={n} aria-pressed={given === n} onClick={() => setGiven(n)}>{n === total ? "Exact" : amount(n).replace(".00", "")}</button>)}
                  </div>
                  <p className="change" role="status">{given === null ? "How much did they give you?" : given === total ? "No change to give." : `Change: ${ghs(given - total)}`}</p>
                </div>
              )}
              <p className="sum"><span>{items ? `Total, ${items} item${items === 1 ? "" : "s"} (GHS)` : "Total (GHS)"}</span><Rolling value={total} /><span className="visually-hidden">{ghs(total)}</span></p>
              {prompting ? (
                <button className="charge" disabled={busy || items === 0 || !momo} onClick={sendPrompt}><span>{busy ? "Sending the prompt" : items === 0 ? "Nothing to charge yet" : momo ? `Send prompt to ${momo.network}` : "Type their MoMo number"}</span>{items > 0 && !busy && <span aria-hidden="true">{ghs(total)}</span>}</button>
              ) : (
                <button className="charge" disabled={busy || items === 0} onClick={record}><span>{busy ? "Saving the receipt" : items === 0 ? "Nothing to record yet" : method === "momo" ? "Record MoMo payment" : "Record cash payment"}</span>{items > 0 && !busy && <span aria-hidden="true">{ghs(total)}</span>}</button>
              )}
            </div>
          </>
        )}
      </section>
    </>
  );
}

/** The panel while a MoMo prompt is out: what was asked, a clock, and the one thing the cashier can do next. */
function Waiting({ payment, code, busy, error, onCode, onSendCode, onStop, onRetry }: {
  payment: Payment; code: string; busy: boolean; error: string;
  onCode: (v: string) => void; onSendCode: () => void; onStop: () => void; onRetry: () => void;
}) {
  const [left, setLeft] = useState(180);
  useEffect(() => {
    if (payment.status !== "pending") return;
    const t = setInterval(() => setLeft((s) => Math.max(0, s - 1)), 1000);
    return () => clearInterval(t);
  }, [payment.status]);
  const who = `${payment.network} ${spaced(payment.phone)}`;
  const over = payment.status === "failed" || payment.status === "cancelled";
  return (
    <div className={`waiting${over ? " over" : ""}`}>
      <div role="status" aria-live="polite">
        {!over && <span className="ping" aria-hidden="true"><Icon name="phone" size={26} /></span>}
        <strong className="sum-done">{ghs(payment.amount_pesewas)}</strong>
        {payment.status === "pending" && <>
          <h2>Waiting for the customer</h2>
          <p>{payment.message === "Checking whether the prompt went through"
            ? `Checking that the prompt reached ${who}.`
            : `A prompt went to ${who}. They approve it with their MoMo PIN.`}</p>
          <p className="clock">{Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")} left</p>
        </>}
        {payment.status === "otp" && <>
          <h2>Ask for the code</h2>
          <p>{payment.message || `${payment.network} sent ${spaced(payment.phone)} a code.`}</p>
        </>}
        {over && <>
          <h2>{payment.status === "cancelled" ? "Prompt cancelled" : "Not paid"}</h2>
          <p>{(payment.message || "The payment didn't go through").replace(/\.?$/, ".")} Nothing was sold{payment.may_still_pay ? ". If they still approve it, the sale is recorded by itself." : "."}</p>
        </>}
        {payment.test_mode && <p className="test-mode">Test mode: no real money moves.</p>}
      </div>
      {error && <p className="problem" role="alert">{error}</p>}
      {payment.status === "otp" && (
        <form className="one-code" onSubmit={(e) => { e.preventDefault(); onSendCode(); }}>
          <label className="ref">Code from {payment.network}
            <input value={code} onChange={(e) => onCode(e.target.value)} inputMode="numeric" autoComplete="one-time-code" placeholder="123456" autoFocus />
          </label>
          <button className="charge" disabled={busy || code.trim().length < 3}><span>{busy ? "Checking" : "Send the code"}</span></button>
        </form>
      )}
      {over ? <button className="charge" onClick={onRetry} autoFocus><span>Back to the sale</span></button>
        : <button className="quiet-stop" onClick={onStop}>Stop waiting</button>}
    </div>
  );
}
