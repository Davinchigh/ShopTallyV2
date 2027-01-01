/** Saved receipt after a sale: total, change or note, WhatsApp share, next customer. */

import { ghs } from "../../lib/money";
import { type Receipt, receiptNo, receiptText } from "../../lib/sale";
import { TallyMark } from "../ui";

/** Confirmation shown in the sale panel once the receipt is written. */
export function ReceiptView({ shopName, receipt, onNext }: { shopName: string; receipt: Receipt; onNext: () => void }) {
  return (
    <div className="saved">
      <div role="status">
        <TallyMark />
        <p>
          Receipt {receiptNo(receipt.id)}, {receipt.method === "momo" ? "MoMo" : "cash"}
        </p>
        <strong className="sum-done">{ghs(receipt.total)}</strong>
        <p className={receipt.change > 0 ? "give" : undefined}>
          {receipt.change > 0 ? `Give ${ghs(receipt.change)} change.` : (receipt.note ?? "Saved. Your stock is up to date.")}
        </p>
      </div>
      <a
        className="share"
        href={`https://wa.me/?text=${encodeURIComponent(receiptText(shopName, receipt))}`}
        target="_blank"
        rel="noopener noreferrer"
      >
        Send the receipt on WhatsApp
      </a>
      <button className="charge" onClick={onNext} autoFocus>
        Next customer
      </button>
    </div>
  );
}
