/** Upload a MoMo statement and keep the match result. */

import { useRef, useState } from "react";
import { api, type Reconciliation } from "../api";

/** Run reconciliation on a chosen or dropped CSV, including the sample statement. */
export function useReconcile() {
  const [result, setResult] = useState<Reconciliation | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [over, setOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  async function run(file: File) {
    setBusy(true);
    setError("");
    try {
      setResult(await api.reconcile(file));
    } catch (e) {
      setResult(null);
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function useSample() {
    const res = await fetch("/momo_statement_sample.csv");
    run(new File([await res.blob()], "momo_statement_sample.csv", { type: "text/csv" }));
  }

  const diff = result?.difference_pesewas ?? 0;
  return { result, error, busy, over, setOver, input, run, useSample, diff };
}
