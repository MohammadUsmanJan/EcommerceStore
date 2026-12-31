"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { OrderSummary, ReasonForm } from "@/components/order-view";
import { useStore } from "@/components/store";
import { api } from "@/lib/api";
import { mockPay, payOrder } from "@/lib/payment";
import type { Order } from "@/lib/types";

export default function OrderPage() {
  const { number } = useParams<{ number: string }>();
  const { ready, toast, refresh } = useStore();
  const [order, setOrder] = useState<Order | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [mock, setMock] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => { setToken(new URLSearchParams(location.search).get("token") ?? ""); }, []);
  const load = useCallback(async () => {
    if (token === null) return;
    try { setOrder(await api<Order>(`orders/${encodeURIComponent(number)}`, { headers: { "X-Order-Token": token } })); }
    catch (e) { setError((e as Error).message); }
  }, [number, token]);
  useEffect(() => { if (ready) load(); }, [ready, load]);

  const act = async (fn: () => Promise<unknown>) => {
    try { await fn(); } catch (e) { toast((e as Error).message); }
    await load(); await refresh();
  };

  if (error) return <div className="wrap py-20 text-center"><p>{error}</p><Link className="btn mt-4" href="/track">Track an order</Link></div>;
  if (!order) return <p className="wrap py-20 text-center">Loading your order…</p>;
  const headers = { "X-Order-Token": token ?? "" };
  const paying = order.can_pay;

  return (
    <div className="wrap space-y-6 py-10">
      <header>
        <p className="eyebrow">Order {order.number}</p>
        <h1>{paying ? (order.payment_status === "failed" ? "Payment did not go through" : order.payment_status === "pending" ? "Payment is being confirmed" : "Complete your payment") : order.status === "confirmed" ? "Thank you, your order is confirmed" : order.status_label}</h1>
        {paying && <p className="mt-2 text-muted">We are holding your items for a short while. {order.payment_status === "pending" && "If money has left your account, do not pay again; this page will update."}</p>}
      </header>
      <div className="flex flex-wrap items-center gap-3">
        {paying && <button className="btn" onClick={() => act(async () => { if ((await payOrder(number, token ?? "")).mock) setMock(true); })}>{order.payment_status === "failed" ? "Retry payment" : "Pay now"}</button>}
        {order.payment_status === "pending" && <button className="btn-line" onClick={load}>Refresh status</button>}
        {order.status !== "pending_payment" && <a className="btn-line" href={`/api/orders/${order.number}/invoice?token=${encodeURIComponent(token ?? "")}`}>Download invoice</a>}
        {order.can_cancel && <button className="link text-sm" onClick={() => confirm("Cancel this order?") && act(() => api(`orders/${number}/cancel`, { method: "POST", headers }))}>Cancel order</button>}
      </div>
      {mock && paying && (
        <div className="panel !border-gold">
          <p className="mb-2 text-sm"><strong>Test payment.</strong> No Razorpay keys are set, so choose what the gateway should answer. No money moves.</p>
          <div className="flex flex-wrap gap-2">
            {(["success", "failure", "pending"] as const).map((o) => <button key={o} className="btn-line" onClick={() => act(() => mockPay(number, token ?? "", o))}>Simulate {o}</button>)}
          </div>
        </div>
      )}
      {order.can_return && <ReasonForm label="Request return" onSubmit={(reason) => act(() => api(`orders/${number}/return`, { body: { reason }, headers }))} />}
      <OrderSummary o={order} />
      <p className="text-sm">Need help? <Link className="link" href={`/contact?order=${order.number}`}>Contact support</Link></p>
    </div>
  );
}
