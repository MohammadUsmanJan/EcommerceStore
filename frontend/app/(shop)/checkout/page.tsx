"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { AddressFields, emptyAddress } from "@/components/address-fields";
import { useStore } from "@/components/store";
import { Totals } from "@/components/totals";
import { api } from "@/lib/api";
import { day, inr } from "@/lib/format";
import { payOrder } from "@/lib/payment";
import type { Address, Cart } from "@/lib/types";

export default function Checkout() {
  const { user, cart, ready, refresh } = useStore();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [address, setAddress] = useState<Address>(emptyAddress);
  const [saved, setSaved] = useState<Address[]>([]);
  const [addressId, setAddressId] = useState<number | null>(null);
  const [method, setMethod] = useState<"online" | "cod">("online");
  const [save, setSave] = useState(true);
  const [consent, setConsent] = useState(false);
  const [quote, setQuote] = useState<Cart | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  // One key per intended order: a double click or network retry cannot create a second one.
  const key = useRef("");

  useEffect(() => {
    if (!user) return;
    setEmail(user.email ?? "");
    api<Address[]>("addresses").then((list) => { setSaved(list); if (list[0]) setAddressId(list[0].id!); });
  }, [user]);

  const current = saved.find((a) => a.id === addressId) ?? address;
  const pin = current.pincode, country = current.country;

  useEffect(() => { key.current = ""; }, [pin, method, addressId, email]);
  useEffect(() => {
    const t = setTimeout(() => {
      const q = pin.length >= 3 ? `pincode=${encodeURIComponent(pin)}&country=${country}&` : "";
      api<Cart>(`cart?${q}payment_method=${method}`).then(setQuote).catch((e) => setError(e.message));
    }, 300);
    return () => clearTimeout(t);
  }, [pin, country, method, cart]);

  if (!ready || !quote) return <p className="wrap py-20 text-center">Preparing checkout…</p>;
  if (!quote.items.length) return <div className="wrap py-20 text-center"><p>Your bag is empty.</p><Link className="btn mt-4" href="/shop">Shop now</Link></div>;
  const t = quote.totals, d = quote.delivery;

  async function place(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setError("");
    key.current ||= crypto.randomUUID();
    try {
      const order = await api<{ number: string; token: string; status: string }>("checkout", {
        headers: { "Idempotency-Key": key.current },
        body: { email, payment_method: method, reminder_consent: consent, ...(addressId ? { address_id: addressId } : { address, save_address: !!user && save }) },
      });
      const url = `/order/${order.number}?token=${order.token}`;
      if (method === "online") {
        // Whatever happens in the payment window, the order page shows the truth and offers a retry.
        await payOrder(order.number, order.token).catch(() => null);
      }
      await refresh();
      router.push(url);
    } catch (err) {
      key.current = "";
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={place} className="wrap grid gap-10 py-10 lg:grid-cols-[1fr_24rem]">
      <div className="space-y-8">
        <h1>Checkout</h1>
        <section>
          <h2 className="mb-3">Contact</h2>
          {!user && <p className="mb-2 text-sm">Checking out as a guest. <Link className="link" href="/login?next=/checkout">Sign in</Link></p>}
          <label className="label">Email for order updates<input type="email" className="input mt-1" required={!user} value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" /></label>
          <label className="mt-2 flex gap-2 text-sm"><input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />Email me a reminder if I leave items in my bag</label>
        </section>
        <section>
          <h2 className="mb-3">Delivery address</h2>
          {saved.length > 0 && (
            <div className="mb-4 grid gap-2 sm:grid-cols-2">
              {saved.map((a) => (
                <label key={a.id} className={`panel flex gap-2 text-sm ${a.id === addressId ? "!border-gold" : ""}`}>
                  <input type="radio" name="addr" checked={a.id === addressId} onChange={() => setAddressId(a.id!)} />
                  <span>{a.full_name}<br />{a.line1}, {a.city} {a.pincode}<br />{a.phone}</span>
                </label>
              ))}
              <label className="panel flex gap-2 text-sm"><input type="radio" name="addr" checked={!addressId} onChange={() => setAddressId(null)} />Use a new address</label>
            </div>
          )}
          {!addressId && <AddressFields value={address} onChange={setAddress} />}
          {!addressId && user && <label className="mt-2 flex gap-2 text-sm"><input type="checkbox" checked={save} onChange={(e) => setSave(e.target.checked)} />Save this address</label>}
          {d && !d.serviceable && <p className="error mt-3">{d.message}</p>}
          {d?.serviceable && <p className="mt-3 text-sm">Estimated delivery {day(d.eta_from!)} to {day(d.eta_to!)}.</p>}
        </section>
        <section>
          <h2 className="mb-3">Payment</h2>
          <label className="panel mb-2 flex gap-3"><input type="radio" checked={method === "online"} onChange={() => setMethod("online")} /><span>Pay online<br /><span className="text-sm text-muted">UPI, credit and debit cards, net banking and wallets through Razorpay</span></span></label>
          <label className="panel flex gap-3"><input type="radio" checked={method === "cod"} disabled={!!d && !d.cod_available} onChange={() => setMethod("cod")} /><span>Cash on Delivery<br /><span className="text-sm text-muted">{d && !d.cod_available ? "Not available for this address" : "Pay when your parcel arrives. A small fee applies."}</span></span></label>
        </section>
      </div>
      <aside className="panel h-fit space-y-4 lg:sticky lg:top-32">
        <h3>Order summary</h3>
        <ul className="space-y-2 text-sm">
          {quote.items.map((i) => <li key={i.id} className="flex justify-between gap-3"><span>{i.name} ({i.option}) × {i.quantity}{i.problem && <em className="block text-red-800">{i.problem}</em>}</span><span>{inr(i.line_total)}</span></li>)}
        </ul>
        {t.coupon_error && <p className="error">{t.coupon_error}</p>}
        <Totals total={t.total} note={`Includes GST of ${inr(t.tax_included)}.`} rows={[
          ["Subtotal", Number(t.subtotal)],
          ...(Number(t.discount) ? [["Discount", Number(t.discount), true] as [string, number, boolean]] : []),
          ["Delivery", t.shipping_known ? (Number(t.shipping) ? Number(t.shipping) : "Free") : "Enter PIN code"],
          ...(Number(t.cod_fee) ? [["Cash on Delivery fee", Number(t.cod_fee)] as [string, number]] : []),
        ]} />
        {error && <p className="error" role="alert">{error}</p>}
        <button className="btn w-full" disabled={busy || quote.items.some((i) => i.problem) || (!!d && !d.serviceable)}>{busy ? "Please wait…" : method === "cod" ? "Place order" : "Pay now"}</button>
      </aside>
    </form>
  );
}
