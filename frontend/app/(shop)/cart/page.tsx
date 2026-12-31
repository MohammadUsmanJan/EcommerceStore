"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useStore } from "@/components/store";
import { Totals } from "@/components/totals";
import { api } from "@/lib/api";
import { inr } from "@/lib/format";
import type { Cart, CartItem } from "@/lib/types";

export default function CartPage() {
  const { cart, setCart, ready, toast } = useStore();
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);

  const run = async (path: string, method: string, body?: unknown) => {
    setBusy(true);
    try { setCart(await api<Cart>(path, { method, body })); }
    catch (e) { toast((e as Error).message); }
    finally { setBusy(false); }
  };

  useEffect(() => {
    if (new URLSearchParams(location.search).get("reminders") === "off") api<{ detail: string }>("cart/reminders-off", { method: "POST" }).then((r) => toast(r.detail));
  }, [toast]);

  if (!ready || !cart) return <p className="wrap py-20 text-center">Loading your bag…</p>;
  const t = cart.totals;
  const blocked = cart.items.some((i) => i.problem);

  const line = (i: CartItem, saved: boolean) => (
    <li key={i.id} className="flex gap-4 border-b border-charcoal/10 py-4">
      <Link href={`/products/${i.slug}`}>{i.image && <img src={i.image} alt={i.name} className="h-28 w-22 object-cover" />}</Link>
      <div className="flex-1 text-sm">
        <h3><Link href={`/products/${i.slug}`}>{i.name}</Link></h3>
        <p className="text-muted">{i.option} · {inr(i.price)}</p>
        {i.problem && <p className="text-red-800">{i.problem}</p>}
        <div className="mt-2 flex flex-wrap items-center gap-4">
          {!saved && (
            <label>Qty{" "}
              <select className="border border-charcoal/25 bg-white px-2 py-1" disabled={busy} value={i.quantity} onChange={(e) => run(`cart/items/${i.id}`, "PATCH", { quantity: Number(e.target.value) })}>
                {Array.from({ length: Math.max(i.max, i.quantity) }, (_, n) => <option key={n + 1}>{n + 1}</option>)}
              </select>
            </label>
          )}
          <button className="link" disabled={busy} onClick={() => run(`cart/items/${i.id}`, "PATCH", { saved_for_later: !saved })}>{saved ? "Move to bag" : "Save for later"}</button>
          <button className="link" disabled={busy} onClick={() => run(`cart/items/${i.id}`, "DELETE")}>Remove</button>
        </div>
      </div>
      {!saved && <p className="text-sm">{inr(i.line_total)}</p>}
    </li>
  );

  return (
    <div className="wrap py-10">
      <h1 className="mb-6">Your bag</h1>
      <div className="grid gap-10 lg:grid-cols-[1fr_22rem]">
        <div>
          {cart.items.length === 0 ? <div className="panel">Your bag is empty. <Link className="link" href="/shop">Start browsing</Link>.</div> : <ul>{cart.items.map((i) => line(i, false))}</ul>}
          {cart.saved.length > 0 && <><h2 className="mt-10">Saved for later</h2><ul>{cart.saved.map((i) => line(i, true))}</ul></>}
        </div>
        {cart.items.length > 0 && (
          <aside className="panel h-fit space-y-4">
            {cart.coupon ? (
              <p className="flex justify-between text-sm"><span>Code <strong>{cart.coupon}</strong></span><button className="link" onClick={() => run("cart/coupon", "DELETE")}>Remove</button></p>
            ) : (
              <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); run("cart/coupon", "POST", { code }); }}>
                <input className="input" placeholder="Coupon code" aria-label="Coupon code" value={code} onChange={(e) => setCode(e.target.value)} required />
                <button className="btn-line">Apply</button>
              </form>
            )}
            {t.coupon_error && <p className="error">{t.coupon_error}</p>}
            <Totals total={t.total} note={`Includes GST of ${inr(t.tax_included)}.`} rows={[
              ["Subtotal", Number(t.subtotal)],
              ...(Number(t.discount) ? [["Coupon discount", Number(t.discount), true] as [string, number, boolean]] : []),
              ["Delivery", "Calculated at checkout"],
            ]} />
            {Number(t.savings) > 0 && <p className="text-sm text-earth">You save {inr(t.savings)} on list prices.</p>}
            {blocked ? <p className="error">Remove or update unavailable items to continue.</p> : <Link href="/checkout" className="btn w-full">Proceed to checkout</Link>}
          </aside>
        )}
      </div>
    </div>
  );
}
