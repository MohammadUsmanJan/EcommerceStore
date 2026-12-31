"use client";

import { useState } from "react";
import { inr, title, when, day } from "@/lib/format";
import type { Order } from "@/lib/types";
import { Totals } from "./totals";

export function OrderSummary({ o }: { o: Order }) {
  const a = o.shipping_address;
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_20rem]">
      <div className="space-y-6">
        <ul className="panel space-y-3">
          {o.items.map((i) => (
            <li key={i.sku} className="flex gap-3 text-sm">
              {i.image && <img src={i.image} alt="" className="h-16 w-13 object-cover" />}
              <span className="flex-1">{i.name}<br /><span className="text-muted">{i.option} × {i.quantity}</span></span><span>{inr(i.total)}</span>
            </li>
          ))}
        </ul>
        <div className="panel">
          <h3 className="mb-3">Timeline</h3>
          <ol className="border-l border-gold pl-4">
            {o.timeline.map((e, i) => (
              <li key={i} className="relative pb-3 text-sm"><span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full bg-gold" /><strong className="font-medium">{e.label}</strong> <span className="text-muted">{when(e.created_at)}</span>{e.note && <p className="text-muted">{e.note}</p>}</li>
            ))}
          </ol>
          {o.shipment && (
            <p className="mt-2 text-sm">{o.shipment.carrier} · {o.shipment.tracking_number || "Tracking number to follow"} · {title(o.shipment.status)}
              {o.shipment.tracking_url && <> · <a className="link" href={o.shipment.tracking_url} target="_blank" rel="noreferrer">Track parcel</a></>}</p>
          )}
          {o.estimated_delivery && !["delivered", "cancelled", "refunded", "returned"].includes(o.status) && <p className="text-sm">Estimated delivery by {day(o.estimated_delivery)}</p>}
        </div>
      </div>
      <aside className="space-y-4">
        <div className="panel">
          <Totals total={o.total} note={`Includes GST of ${inr(o.tax_included)}.`} rows={[
            ["Subtotal", Number(o.subtotal)], ...(Number(o.discount) ? [["Discount", Number(o.discount), true] as [string, number, boolean]] : []),
            ["Delivery", Number(o.shipping_fee)], ...(Number(o.cod_fee) ? [["COD fee", Number(o.cod_fee)] as [string, number]] : []),
          ]} />
        </div>
        <div className="panel text-sm"><h3>Delivering to</h3><p>{a.full_name}<br />{a.line1}{a.line2 && `, ${a.line2}`}<br />{a.city}, {a.state} {a.pincode}<br />{a.phone}</p></div>
        <div className="panel text-sm">
          <p>Payment: {o.payment_method === "cod" ? "Cash on Delivery" : "Online"} · {title(o.payment_status)}</p>
          {o.refunds.map((r) => <p key={r.id}>Refund {inr(r.amount)}: {title(r.status)}</p>)}
          {o.returns.map((r) => <p key={r.id}>Return: {title(r.status)}{r.staff_note && ` (${r.staff_note})`}</p>)}
        </div>
      </aside>
    </div>
  );
}

export function ReasonForm({ label, onSubmit }: { label: string; onSubmit: (reason: string) => void }) {
  const [reason, setReason] = useState("");
  return (
    <form className="flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); onSubmit(reason); }}>
      <input className="input !w-72" required maxLength={500} placeholder="Reason" aria-label={`${label} reason`} value={reason} onChange={(e) => setReason(e.target.value)} />
      <button className="btn-line">{label}</button>
    </form>
  );
}
