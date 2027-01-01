/** Till state: basket, cash or MoMo, prompt polling, and recording a sale. */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, type Payment, type Product } from "../api";
import { categories, categoryOf } from "../lib/catalogue";
import { dropHeldSale, heldBasket, holdBasket } from "../lib/heldSale";
import { cartTotal } from "../lib/money";
import { type Basket, bump, momoNumber, type Receipt, spaced, tidy } from "../lib/sale";
import { useGlassThumb } from "../components/ui";
import { useNarrow } from "./useNarrow";

export { dropHeldSale };

/** Drive the Sell screen. The page only renders what this hook returns. */
export function useSell({ isDemo, onSold }: { isDemo: boolean; onSold: () => void }) {
  const [products, setProducts] = useState<Product[] | null>(null);
  const [basket, setBasket] = useState<Basket>(heldBasket);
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
    return api
      .products()
      .then((list) => {
        setProducts(list);
        setBasket((b) => tidy(b, list));
      })
      .catch((e) => setLoadError(e.message));
  }, []);
  useEffect(() => {
    load();
  }, [load]);
  useEffect(() => {
    holdBasket(basket);
  }, [basket]);
  useEffect(() => {
    if (open) heading.current?.focus({ preventScroll: true });
    else if (narrow) tray.current?.focus({ preventScroll: true });
  }, [open, narrow]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = e.target instanceof HTMLInputElement;
      if (e.key === "/" && !typing) {
        e.preventDefault();
        search.current?.focus();
      }
      if (e.key === "Escape") {
        if (typing) (e.target as HTMLInputElement).blur();
        setOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const lines = useMemo(
    () =>
      Object.entries(basket).flatMap(([id, quantity]) => {
        const p = products?.find((x) => x.id === Number(id));
        return p ? [{ p, quantity }] : [];
      }),
    [products, basket],
  );
  const total = cartTotal(lines.map(({ p, quantity }) => ({ productId: p.id, quantity, price: p.price_pesewas })));
  const items = lines.reduce((n, l) => n + l.quantity, 0);
  const tabs = useMemo(() => ["All", ...categories((products ?? []).map((p) => p.sku))], [products]);
  const words = query.toLowerCase().trim();
  const shown = (products ?? []).filter((p) =>
    words ? `${p.name} ${p.sku} ${categoryOf(p.sku) ?? ""}`.toLowerCase().includes(words) : category === "All" || categoryOf(p.sku) === category,
  );

  // A change to the sale makes the cash already counted out of date.
  useEffect(() => {
    setGiven(null);
  }, [total]);

  function change(p: Product, by: number) {
    setReceipt(null);
    setError("");
    setNotice(by > 0 && (basket[p.id] ?? 0) >= p.stock ? `Only ${p.stock} ${p.name} in stock.` : "");
    setBasket((b) => bump(b, p, by));
  }

  const momo = momoNumber(phone);
  const prompting = method === "momo" && !manual;

  function settle(p: Payment) {
    if (p.status !== "paid" || p.sale_id === null) {
      setPayment(p);
      return;
    }
    setReceipt({
      id: p.sale_id,
      total: p.sale_total_pesewas ?? p.amount_pesewas,
      method: "momo",
      change: 0,
      lines: promptLines.current,
      note: `${p.network} ${spaced(p.phone)} approved it.${p.message && p.message !== "Paid" ? ` ${p.message.replace(/^Paid\. /, "")}` : ""}`,
    });
    setPayment(null);
    setBasket({});
    setPhone("");
    setCode("");
    onSold();
    load();
  }

  // While a prompt is out, ask the server every few seconds whether the money has landed.
  useEffect(() => {
    if (payment?.status !== "pending") return;
    let gone = false;
    const timer = setTimeout(() => {
      api
        .payment(payment.reference)
        .then((p) => {
          if (!gone) settle(p);
        })
        .catch(() => {
          if (!gone) setPayment({ ...payment });
        });
    }, 2500);
    return () => {
      gone = true;
      clearTimeout(timer);
    };
  }, [payment]); // eslint-disable-line react-hooks/exhaustive-deps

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
    try {
      settle(await api.sendCode(payment.reference, code.trim()));
      setCode("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function stopWaiting() {
    if (!payment) return;
    const p = await api.cancelPrompt(payment.reference).catch(() => null);
    if (p?.status === "paid") settle(p);
    else setPayment(null);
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
        id: sale.id,
        total: sale.total_pesewas,
        method,
        change: method === "cash" && given ? given - sale.total_pesewas : 0,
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

  return {
    products,
    basket,
    setBasket,
    category,
    setCategory,
    query,
    setQuery,
    method,
    setMethod,
    given,
    setGiven,
    reference,
    setReference,
    showRef,
    setShowRef,
    phone,
    setPhone,
    manual,
    setManual,
    payment,
    setPayment,
    code,
    setCode,
    error,
    setError,
    loadError,
    notice,
    setNotice,
    busy,
    receipt,
    open,
    setOpen,
    narrow,
    panel,
    tray,
    search,
    heading,
    segRef,
    load,
    lines,
    total,
    items,
    tabs,
    shown,
    change,
    momo,
    prompting,
    sendPrompt,
    sendCode,
    stopWaiting,
    next,
    record,
    isDemo,
  };
}
