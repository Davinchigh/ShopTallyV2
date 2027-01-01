/** Till page: wires the sell hook to the product grid and the sale panel. */

import type { Product } from "../api";
import { fly } from "../components/sell/fly";
import { ProductGrid } from "../components/sell/ProductGrid";
import { ReceiptView } from "../components/sell/ReceiptView";
import { SalePanel } from "../components/sell/SalePanel";
import { Waiting } from "../components/sell/Waiting";
import { useSell } from "../hooks/useSell";
import { ghs } from "../lib/money";

export { dropHeldSale } from "../lib/heldSale";

/** The Sell screen. */
export default function Sell({ shopName, isDemo, onSold }: { shopName: string; isDemo: boolean; onSold: () => void }) {
  const till = useSell({ isDemo, onSold });

  function add(p: Product, tile: HTMLElement) {
    if ((till.basket[p.id] ?? 0) < p.stock) fly(tile.querySelector(".pic > *"), till.narrow ? till.tray.current : till.panel.current);
    till.change(p, 1);
  }

  return (
    <>
      <ProductGrid
        products={till.products}
        basket={till.basket}
        shown={till.shown}
        tabs={till.tabs}
        category={till.category}
        query={till.query}
        words={till.query.toLowerCase().trim()}
        loadError={till.loadError}
        isDemo={isDemo}
        narrow={till.narrow}
        search={till.search}
        onQuery={till.setQuery}
        onCategory={till.setCategory}
        onAdd={add}
        onRetry={till.load}
        inert={(till.narrow && till.open) || till.payment !== null}
      />

      {till.narrow && !till.open && till.items > 0 && (
        <button className="tray" ref={till.tray} onClick={() => till.setOpen(true)}>
          <span>
            {till.items} item{till.items === 1 ? "" : "s"}
          </span>
          <span>{ghs(till.total)}</span>
        </button>
      )}
      {till.narrow && <div className={`dim${till.open ? " on" : ""}`} onClick={() => till.setOpen(false)} aria-hidden="true" />}

      <section className={`money${till.open ? " open" : ""}`} ref={till.panel} aria-label="This sale" inert={till.narrow && !till.open}>
        {till.receipt ? (
          <ReceiptView shopName={shopName} receipt={till.receipt} onNext={till.next} />
        ) : till.payment ? (
          <Waiting
            payment={till.payment}
            code={till.code}
            busy={till.busy}
            error={till.error}
            onCode={till.setCode}
            onSendCode={till.sendCode}
            onStop={till.stopWaiting}
            onRetry={() => {
              till.setPayment(null);
              till.setError("");
            }}
          />
        ) : (
          <SalePanel
            heading={till.heading}
            items={till.items}
            lines={till.lines}
            total={till.total}
            notice={till.notice}
            error={till.error}
            method={till.method}
            prompting={till.prompting}
            manual={till.manual}
            phone={till.phone}
            momo={till.momo}
            isDemo={isDemo}
            showRef={till.showRef}
            reference={till.reference}
            given={till.given}
            busy={till.busy}
            narrow={till.narrow}
            segRef={till.segRef}
            onClear={() => {
              till.setBasket({});
              till.setNotice("");
              till.setOpen(false);
            }}
            onClose={() => till.setOpen(false)}
            onChange={till.change}
            onMethod={till.setMethod}
            onPhone={till.setPhone}
            onManual={till.setManual}
            onShowRef={till.setShowRef}
            onReference={till.setReference}
            onGiven={till.setGiven}
            onSendPrompt={till.sendPrompt}
            onRecord={till.record}
          />
        )}
      </section>
    </>
  );
}
