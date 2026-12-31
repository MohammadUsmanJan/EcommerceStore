"use client";

import { api } from "./api";

type Start = { provider: "razorpay" | "mock"; key_id: string; gateway_order_id: string; amount: number; currency: string; name: string; prefill: Record<string, string> };
type Result = { razorpay_order_id: string; razorpay_payment_id: string; razorpay_signature: string };

declare global {
  interface Window { Razorpay?: new (options: Record<string, unknown>) => { open: () => void; on: (e: string, f: () => void) => void } }
}

const loadScript = () => new Promise<void>((resolve, reject) => {
  if (window.Razorpay) return resolve();
  const s = document.createElement("script");
  s.src = "https://checkout.razorpay.com/v1/checkout.js";
  s.onload = () => resolve();
  s.onerror = () => reject(new Error("Could not load the payment window. Check your connection."));
  document.body.appendChild(s);
});

/** Opens the Razorpay window and verifies the result on the server. Resolves when the window is done. */
export async function payOrder(number: string, token: string) {
  const headers = { "X-Order-Token": token };
  const start = await api<Start>(`orders/${number}/pay`, { method: "POST", headers });
  if (start.provider === "mock") return { mock: true as const };
  await loadScript();
  const result = await new Promise<Result | null>((resolve) => {
    const rzp = new window.Razorpay!({
      key: start.key_id, order_id: start.gateway_order_id, amount: start.amount, currency: start.currency, name: start.name,
      prefill: start.prefill, theme: { color: "#2b2826" }, handler: resolve, modal: { ondismiss: () => resolve(null) },
    });
    rzp.open();
  });
  if (result) await api(`orders/${number}/verify`, { body: result, headers });
  return { mock: false as const };
}

export async function mockPay(number: string, token: string, outcome: "success" | "failure" | "pending") {
  const headers = { "X-Order-Token": token };
  await api(`orders/${number}/pay`, { method: "POST", headers });
  const result = await api<Result>(`orders/${number}/mock-pay`, { body: { outcome }, headers });
  await api(`orders/${number}/verify`, { body: result, headers });
}
