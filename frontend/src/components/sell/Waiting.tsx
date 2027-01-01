/** The panel while a MoMo prompt is out: what was asked, a clock, and the one thing the cashier can do next. */

import { useEffect, useState } from "react";
import type { Payment } from "../../api";
import { ghs } from "../../lib/money";
import { spaced } from "../../lib/sale";
import { Icon } from "../ui";

/** Waiting, OTP, failed or cancelled prompt. */
export function Waiting({
  payment,
  code,
  busy,
  error,
  onCode,
  onSendCode,
  onStop,
  onRetry,
}: {
  payment: Payment;
  code: string;
  busy: boolean;
  error: string;
  onCode: (v: string) => void;
  onSendCode: () => void;
  onStop: () => void;
  onRetry: () => void;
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
        {!over && (
          <span className="ping" aria-hidden="true">
            <Icon name="phone" size={26} />
          </span>
        )}
        <strong className="sum-done">{ghs(payment.amount_pesewas)}</strong>
        {payment.status === "pending" && (
          <>
            <h2>Waiting for the customer</h2>
            <p>
              {payment.message === "Checking whether the prompt went through"
                ? `Checking that the prompt reached ${who}.`
                : `A prompt went to ${who}. They approve it with their MoMo PIN.`}
            </p>
            <p className="clock">
              {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")} left
            </p>
          </>
        )}
        {payment.status === "otp" && (
          <>
            <h2>Ask for the code</h2>
            <p>{payment.message || `${payment.network} sent ${spaced(payment.phone)} a code.`}</p>
          </>
        )}
        {over && (
          <>
            <h2>{payment.status === "cancelled" ? "Prompt cancelled" : "Not paid"}</h2>
            <p>
              {(payment.message || "The payment didn't go through").replace(/\.?$/, ".")} Nothing was sold
              {payment.may_still_pay ? ". If they still approve it, the sale is recorded by itself." : "."}
            </p>
          </>
        )}
        {payment.test_mode && <p className="test-mode">Test mode: no real money moves.</p>}
      </div>
      {error && (
        <p className="problem" role="alert">
          {error}
        </p>
      )}
      {payment.status === "otp" && (
        <form
          className="one-code"
          onSubmit={(e) => {
            e.preventDefault();
            onSendCode();
          }}
        >
          <label className="ref">
            Code from {payment.network}
            <input
              value={code}
              onChange={(e) => onCode(e.target.value)}
              inputMode="numeric"
              autoComplete="one-time-code"
              placeholder="123456"
              autoFocus
            />
          </label>
          <button className="charge" disabled={busy || code.trim().length < 3}>
            <span>{busy ? "Checking" : "Send the code"}</span>
          </button>
        </form>
      )}
      {over ? (
        <button className="charge" onClick={onRetry} autoFocus>
          <span>Back to the sale</span>
        </button>
      ) : (
        <button className="quiet-stop" onClick={onStop}>
          Stop waiting
        </button>
      )}
    </div>
  );
}
