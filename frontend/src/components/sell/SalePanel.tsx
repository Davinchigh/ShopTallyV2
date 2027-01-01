/** The current sale: lines, cash or MoMo, and the charge button. */

import type { RefObject } from "react";
import type { Product } from "../../api";
import { lookOf } from "../../lib/catalogue";
import { amount, ghs } from "../../lib/money";
import { likelyCash } from "../../lib/sale";
import { Icon } from "../ui";
import { Rolling } from "./RollingTotal";

type Line = { p: Product; quantity: number };

/** Basket, payment method and charge controls. Hidden behind a receipt or a waiting prompt by the parent. */
export function SalePanel({
  heading,
  items,
  lines,
  total,
  notice,
  error,
  method,
  prompting,
  manual,
  phone,
  momo,
  isDemo,
  showRef,
  reference,
  given,
  busy,
  narrow,
  segRef,
  onClear,
  onClose,
  onChange,
  onMethod,
  onPhone,
  onManual,
  onShowRef,
  onReference,
  onGiven,
  onSendPrompt,
  onRecord,
}: {
  heading: RefObject<HTMLHeadingElement | null>;
  items: number;
  lines: Line[];
  total: number;
  notice: string;
  error: string;
  method: "cash" | "momo";
  prompting: boolean;
  manual: boolean;
  phone: string;
  momo: { phone: string; network: string } | null;
  isDemo: boolean;
  showRef: boolean;
  reference: string;
  given: number | null;
  busy: boolean;
  narrow: boolean;
  segRef: RefObject<HTMLDivElement | null>;
  onClear: () => void;
  onClose: () => void;
  onChange: (p: Product, by: number) => void;
  onMethod: (m: "cash" | "momo") => void;
  onPhone: (v: string) => void;
  onManual: (v: boolean) => void;
  onShowRef: (v: boolean) => void;
  onReference: (v: string) => void;
  onGiven: (n: number) => void;
  onSendPrompt: () => void;
  onRecord: () => void;
}) {
  return (
    <>
      <div className="money-top">
        <h2 ref={heading} tabIndex={-1}>
          This sale
        </h2>
        {items > 0 && <button onClick={onClear}>Clear</button>}
        {narrow && <button onClick={onClose}>Add more</button>}
      </div>
      {items === 0 ? (
        <p className="start">Tap a product to start. The sale builds up here.</p>
      ) : (
        <ul className="lines">
          {[...lines].reverse().map(({ p, quantity }) => (
            <li key={p.id}>
              <span className="thumbnail">
                {lookOf(p.sku) ? <img src={lookOf(p.sku)!.photo} alt="" /> : <span aria-hidden="true">{p.name.slice(0, 1)}</span>}
              </span>
              <span className="what">
                {p.name}
                <small>{amount(p.price_pesewas * quantity)}</small>
              </span>
              <span className="step">
                <button aria-label={`One less ${p.name}`} onClick={() => onChange(p, -1)}>
                  <Icon name="minus" size={18} />
                </button>
                <output aria-label={`${p.name} quantity`}>{quantity}</output>
                <button aria-label={`One more ${p.name}`} onClick={() => onChange(p, 1)} aria-disabled={quantity >= p.stock}>
                  <Icon name="plus" size={18} />
                </button>
              </span>
            </li>
          ))}
        </ul>
      )}
      <div className="pay-area">
        <p className="notice" role="status">
          {notice}
        </p>
        {error && (
          <p className="problem" role="alert">
            {error}
          </p>
        )}
        <div className="seg" role="group" aria-label="How they paid" ref={segRef}>
          <span className="thumb" aria-hidden="true" />
          <button aria-pressed={method === "momo"} onClick={() => onMethod("momo")}>
            MoMo
          </button>
          <button aria-pressed={method === "cash"} onClick={() => onMethod("cash")}>
            Cash
          </button>
        </div>
        {items > 0 && prompting && (
          <div className="momo-to">
            <label className="ref">
              Customer's MoMo number
              <span className="phone-field">
                <input
                  value={phone}
                  onChange={(e) => onPhone(e.target.value)}
                  placeholder={isDemo ? "Any made-up number" : "024 123 4567"}
                  type="tel"
                  inputMode="tel"
                  autoComplete="off"
                />
                {momo && (
                  <span className="net" data-net={momo.network}>
                    {momo.network}
                  </span>
                )}
              </span>
            </label>
            <button className="add-ref" onClick={() => onManual(true)}>
              They already sent it to your number
            </button>
          </div>
        )}
        {items > 0 && method === "momo" && manual && (
          <button
            className="add-ref"
            onClick={() => {
              onManual(false);
              onShowRef(false);
            }}
          >
            Send them a prompt instead
          </button>
        )}
        {items > 0 && method === "momo" && manual &&
          (showRef ? (
            <label className="ref">
              MoMo transaction ID
              <input
                value={reference}
                onChange={(e) => onReference(e.target.value)}
                placeholder="MP261105.0812.A1"
                autoCapitalize="characters"
                autoCorrect="off"
                spellCheck={false}
                autoFocus
              />
            </label>
          ) : (
            <button className="add-ref" onClick={() => onShowRef(true)}>
              Add the transaction ID, if you have it
            </button>
          ))}
        {items > 0 && method === "cash" && (
          <div>
            <div className="notes-given" role="group" aria-label="Cash they gave you">
              {likelyCash(total).map((n) => (
                <button key={n} aria-pressed={given === n} onClick={() => onGiven(n)}>
                  {n === total ? "Exact" : amount(n).replace(".00", "")}
                </button>
              ))}
            </div>
            <p className="change" role="status">
              {given === null ? "How much did they give you?" : given === total ? "No change to give." : `Change: ${ghs(given - total)}`}
            </p>
          </div>
        )}
        <p className="sum">
          <span>{items ? `Total, ${items} item${items === 1 ? "" : "s"} (GHS)` : "Total (GHS)"}</span>
          <Rolling value={total} />
          <span className="visually-hidden">{ghs(total)}</span>
        </p>
        {prompting ? (
          <button className="charge" disabled={busy || items === 0 || !momo} onClick={onSendPrompt}>
            <span>
              {busy ? "Sending the prompt" : items === 0 ? "Nothing to charge yet" : momo ? `Send prompt to ${momo.network}` : "Type their MoMo number"}
            </span>
            {items > 0 && !busy && <span aria-hidden="true">{ghs(total)}</span>}
          </button>
        ) : (
          <button className="charge" disabled={busy || items === 0} onClick={onRecord}>
            <span>
              {busy ? "Saving the receipt" : items === 0 ? "Nothing to record yet" : method === "momo" ? "Record MoMo payment" : "Record cash payment"}
            </span>
            {items > 0 && !busy && <span aria-hidden="true">{ghs(total)}</span>}
          </button>
        )}
      </div>
    </>
  );
}
