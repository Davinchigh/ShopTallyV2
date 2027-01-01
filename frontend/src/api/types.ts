/** JSON shapes returned by the ShopTally API. Money fields are whole pesewas. */

export type Product = {
  id: number;
  name: string;
  sku: string;
  price_pesewas: number;
  stock: number;
  reorder_level: number;
  low_stock: boolean;
};

export type SaleItem = { product_id: number; quantity: number; unit_price_pesewas: number };

export type Sale = {
  id: number;
  payment_method: "cash" | "momo";
  momo_reference: string | null;
  customer_phone: string | null;
  total_pesewas: number;
  created_at: string;
  items: SaleItem[];
};

export type Payment = {
  reference: string;
  status: "pending" | "otp" | "paid" | "failed" | "cancelled";
  message: string | null;
  network: string;
  phone: string;
  amount_pesewas: number;
  test_mode: boolean;
  simulated: boolean;
  may_still_pay: boolean;
  sale_id: number | null;
  sale_total_pesewas: number | null;
};

export type Daily = {
  date: string;
  sales_count: number;
  cash_pesewas: number;
  momo_pesewas: number;
  total_pesewas: number;
  low_stock: Product[];
};

export type Match = {
  sale_id: number;
  transaction_id: string;
  amount_pesewas: number;
  method: string;
  minutes_apart: number;
};

export type Flag = {
  kind: "unrecorded_payment" | "missing_payment" | "amount_mismatch" | "duplicate_transaction";
  message: string;
  sale_id: number | null;
  transaction_id: string | null;
  expected_pesewas: number | null;
  received_pesewas: number | null;
};

export type Reconciliation = {
  period_start: string | null;
  period_end: string | null;
  statement_rows: number;
  skipped_rows: string[];
  momo_sales_count: number;
  expected_pesewas: number;
  received_pesewas: number;
  matched_pesewas: number;
  difference_pesewas: number;
  matches: Match[];
  exceptions: Flag[];
};

export type Shop = { id: number; name: string; email: string };
