/** Stock list, add-product form and restock sheet state. */

import { type FormEvent, useEffect, useState } from "react";
import { api, type Product } from "../api";
import { toPesewas } from "../lib/money";

const blank = { name: "", sku: "", price: "", stock: "0", reorder: "5" };

/** Load products and handle add / restock. `onChanged` refreshes other screens and shows a toast. */
export function useStock(onChanged: (message: string) => void) {
  const [products, setProducts] = useState<Product[] | null>(null);
  const [error, setError] = useState("");
  const [form, setForm] = useState(blank);
  const [formError, setFormError] = useState("");
  const [adding, setAdding] = useState(false);
  const [target, setTarget] = useState<Product | null>(null);
  const [came, setCame] = useState(10);
  const [busy, setBusy] = useState(false);

  const load = () => api.products().then(setProducts).catch((e) => setError(e.message));
  useEffect(() => {
    load();
  }, []);

  async function add(e: FormEvent) {
    e.preventDefault();
    setFormError("");
    const price = toPesewas(form.price);
    if (price === null) return setFormError("Enter a price like 45 or 12.50.");
    setBusy(true);
    try {
      await api.addProduct({
        name: form.name.trim(),
        sku: form.sku.trim(),
        price_pesewas: price,
        stock: Number(form.stock),
        reorder_level: Number(form.reorder),
      });
      setForm(blank);
      setAdding(false);
      onChanged(`${form.name.trim()} added to your stock`);
    } catch (err) {
      setFormError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function restock() {
    if (!target || came <= 0) return;
    setBusy(true);
    try {
      await api.restock(target.id, came);
      setTarget(null);
      onChanged(`${came} × ${target.name} added. ${target.stock + came} in stock now.`);
    } catch (err) {
      setError((err as Error).message);
      setTarget(null);
    } finally {
      setBusy(false);
    }
  }

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });
  const low = (products ?? []).filter((p) => p.low_stock || p.stock === 0).length;

  return {
    products,
    error,
    form,
    formError,
    adding,
    setAdding,
    target,
    setTarget,
    came,
    setCame,
    busy,
    add,
    restock,
    set,
    low,
    load,
  };
}
