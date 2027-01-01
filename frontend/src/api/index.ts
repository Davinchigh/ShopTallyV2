/** One function per API endpoint. Pages and hooks import from here. */

import { request } from "./client";
import type { Daily, Payment, Product, Reconciliation, Sale, Shop } from "./types";

export { ApiError, token } from "./client";
export type { Daily, Flag, Match, Payment, Product, Reconciliation, Sale, SaleItem, Shop } from "./types";

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string }>("/api/auth/login", {
      method: "POST",
      body: new URLSearchParams({ username: email, password }),
    }),
  register: (shop_name: string, email: string, password: string) =>
    request<{ access_token: string }>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ shop_name, email, password }),
    }),
  me: () => request<Shop>("/api/auth/me"),
  products: () => request<Product[]>("/api/products"),
  addProduct: (p: { name: string; sku: string; price_pesewas: number; stock: number; reorder_level: number }) =>
    request<Product>("/api/products", { method: "POST", body: JSON.stringify(p) }),
  restock: (id: number, quantity: number) =>
    request<Product>(`/api/products/${id}/restock`, { method: "POST", body: JSON.stringify({ quantity }) }),
  sell: (body: { items: { product_id: number; quantity: number }[]; payment_method: "cash" | "momo"; momo_reference?: string }) =>
    request<{ id: number; total_pesewas: number }>("/api/sales", { method: "POST", body: JSON.stringify(body) }),
  prompt: (items: { product_id: number; quantity: number }[], phone: string) =>
    request<Payment>("/api/payments/momo", { method: "POST", body: JSON.stringify({ items, phone }) }),
  payment: (reference: string) => request<Payment>(`/api/payments/${encodeURIComponent(reference)}`),
  sendCode: (reference: string, otp: string) =>
    request<Payment>(`/api/payments/${encodeURIComponent(reference)}/otp`, { method: "POST", body: JSON.stringify({ otp }) }),
  cancelPrompt: (reference: string) =>
    request<Payment>(`/api/payments/${encodeURIComponent(reference)}/cancel`, { method: "POST" }),
  sales: (start: string, end: string) =>
    request<Sale[]>(`/api/sales?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}&limit=500`),
  daily: (day?: string) => request<Daily>(`/api/reports/daily${day ? `?day=${day}` : ""}`),
  reconcile: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<Reconciliation>("/api/reconciliation", { method: "POST", body: form });
  },
};
