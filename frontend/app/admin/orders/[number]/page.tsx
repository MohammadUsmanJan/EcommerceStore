"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Table } from "@/components/admin/resource";
import { OrderSummary } from "@/components/order-view";
import { useStore } from "@/components/store";
import { api } from "@/lib/api";
import { inr, title } from "@/lib/format";
import type { Order } from "@/lib/types";

export default function AdminOrder() {
  const { number } = useParams<{ number: string }>();
  const { toast } = useStore();
  const [o, setO] = useState<Order | null>(null);
  const [note, setNote] = useState("");
  const [ship, setShip] = useState({ carrier: "", tracking_number: "", tracking_url: "" });
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => api<Order>(`admin/orders/${number}`).then(setO).catch((e) => toast(e.message)), [number, toast]);
  useEffect(() => { load(); }, [load]);
  if (!o) return <p>Loading…</p>;
  const act = async (path: string, body: unknown = {}) => {
    setBusy(true); // one change at a time, so an older response cannot overwrite a newer one
    try { setO(await api<Order>(`admin/orders/${number}/${path}`, { method: "POST", body })); setNote(""); toast("Updated"); }
    catch (e) { toast((e as Error).message); }
    finally { setBusy(false); }
  };
  return (
    <>
      <h1>Order {o.number}</h1>
      <p>{o.status_label} · payment {title(o.payment_status)} · shipment {title(o.shipment_status)} · {o.email} {o.phone}</p>
      <div className="panel space-y-3">
        <input className="input" placeholder="Note for the timeline (optional, visible to the customer)" aria-label="Status note" value={note} onChange={(e) => setNote(e.target.value)} />
        <div className="flex flex-wrap gap-2">
          {o.transitions?.map((s) => <button key={s} className="btn-line" disabled={busy} onClick={() => (s !== "cancelled" || confirm("Cancel this order and refund any payment?")) && act("status", { status: s, note })}>Mark {title(s)}</button>)}
          <a className="btn-line" href={`/api/admin/orders/${o.number}/invoice`}>Invoice</a>
        </div>
      </div>
      {["confirmed", "processing", "packed", "shipped", "out_for_delivery"].includes(o.status) && (
        <form className="panel flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); act("shipment", ship); }}>
          <label className="label">Carrier<input className="input mt-1" required value={ship.carrier} onChange={(e) => setShip({ ...ship, carrier: e.target.value })} /></label>
          <label className="label">Tracking number<input className="input mt-1" required value={ship.tracking_number} onChange={(e) => setShip({ ...ship, tracking_number: e.target.value })} /></label>
          <label className="label">Tracking link<input className="input mt-1" type="url" value={ship.tracking_url} onChange={(e) => setShip({ ...ship, tracking_url: e.target.value })} /></label>
          <button className="btn" disabled={busy}>Save tracking</button>
          <button type="button" className="btn-line" disabled={busy} onClick={() => act("book")}>Book with Shiprocket</button>
        </form>
      )}
      <OrderSummary o={o} />
      <h3>Payment records</h3>
      <Table head={["Provider", "Payment ID", "Method", "Amount", "Status"]} rows={(o.payments ?? []).map((p) => [p.provider, p.gateway_payment_id ?? "—", p.method || "—", inr(p.amount), title(p.status)])} />
    </>
  );
}
