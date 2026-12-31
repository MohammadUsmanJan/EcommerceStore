"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AddressFields, emptyAddress } from "@/components/address-fields";
import { ProductCard } from "@/components/product-card";
import { useStore } from "@/components/store";
import { api } from "@/lib/api";
import { day, inr } from "@/lib/format";
import type { Address, Card, Order, Page } from "@/lib/types";

const TABS = ["Orders", "Wishlist", "Addresses", "Profile"] as const;

export default function Account() {
  const { user, ready, refresh, toast, wishlist } = useStore();
  const router = useRouter();
  const [tab, setTab] = useState<(typeof TABS)[number]>("Orders");
  const [orders, setOrders] = useState<Page<Order> | null>(null);
  const [page, setPage] = useState(1);
  const [wished, setWished] = useState<Card[]>([]);
  const [addresses, setAddresses] = useState<Address[]>([]);
  const [editing, setEditing] = useState<Address | null>(null);
  const [profile, setProfile] = useState({ first_name: "", last_name: "", marketing_consent: false });
  const [pw, setPw] = useState({ current: "", password: "" });
  const [code, setCode] = useState("");

  useEffect(() => { if (ready && !user) router.replace("/login?next=/account"); }, [ready, user, router]);
  useEffect(() => { if (user) setProfile({ first_name: user.first_name, last_name: user.last_name, marketing_consent: user.marketing_consent }); }, [user]);
  useEffect(() => { if (user) api<Page<Order>>(`account/orders?page=${page}`).then(setOrders); }, [user, page]);
  useEffect(() => { if (user && tab === "Wishlist") api<Card[]>("wishlist").then(setWished); }, [user, tab, wishlist]);
  const loadAddresses = () => api<Address[]>("addresses").then(setAddresses);
  useEffect(() => { if (user) loadAddresses(); }, [user]);

  if (!user) return <p className="wrap py-20 text-center">Loading…</p>;
  const run = async (fn: () => Promise<unknown>, ok?: string) => { try { await fn(); if (ok) toast(ok); } catch (e) { toast((e as Error).message); } };

  return (
    <div className="wrap py-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1>Hello{user.first_name && `, ${user.first_name}`}</h1>
        <div className="flex gap-3">
          {user.role !== "customer" && <Link href="/admin" className="btn-line">Admin dashboard</Link>}
          <button className="btn-line" onClick={() => run(async () => { await api("auth/logout", { method: "POST" }); await refresh(); router.push("/"); })}>Sign out</button>
        </div>
      </div>
      {!user.email_verified && !user.phone_verified && (
        <form className="panel my-4 flex flex-wrap items-center gap-2 text-sm" onSubmit={(e) => { e.preventDefault(); run(async () => { await api("auth/verify", { body: { code } }); await refresh(); }, "Verified"); }}>
          <span>Verify your account:</span><input className="input !w-32" placeholder="6-digit code" aria-label="Verification code" value={code} onChange={(e) => setCode(e.target.value)} />
          <button className="btn">Verify</button><button type="button" className="link" onClick={() => run(() => api("auth/resend", { method: "POST" }), "Code sent")}>Send code</button>
        </form>
      )}
      <div role="tablist" className="my-6 flex gap-6 border-b border-charcoal/15">
        {TABS.map((t) => <button key={t} role="tab" aria-selected={t === tab} onClick={() => setTab(t)} className={`pb-2 text-sm uppercase tracking-widest ${t === tab ? "border-b-2 border-gold" : "text-muted"}`}>{t}</button>)}
      </div>

      {tab === "Orders" && (
        <div className="space-y-3">
          {orders?.count === 0 && <p>No orders yet. <Link className="link" href="/shop">Browse the collection</Link>.</p>}
          {orders?.results.map((o) => (
            <Link key={o.number} href={`/order/${o.number}`} className="panel flex flex-wrap justify-between gap-3 hover:border-gold">
              <span>{o.number}<br /><span className="text-sm text-muted">{day(o.created_at)} · {o.items.length} item(s)</span></span>
              <span className="text-right">{inr(o.total)}<br /><span className="text-sm text-earth">{o.status_label}</span></span>
            </Link>
          ))}
          {orders && (orders.previous || orders.next) && <div className="flex gap-3"><button className="btn-line" disabled={!orders.previous} onClick={() => setPage(page - 1)}>Newer</button><button className="btn-line" disabled={!orders.next} onClick={() => setPage(page + 1)}>Older</button></div>}
        </div>
      )}
      {tab === "Wishlist" && (wished.length ? <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">{wished.map((p) => <ProductCard key={p.id} p={p} />)}</div> : <p>Your wishlist is empty.</p>)}
      {tab === "Addresses" && (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            {addresses.map((a) => (
              <div key={a.id} className="panel text-sm">
                {a.is_default && <p className="eyebrow">Default</p>}
                <p>{a.full_name}<br />{a.line1}, {a.city}, {a.state} {a.pincode}<br />{a.phone}</p>
                <div className="mt-2 flex gap-4"><button className="link" onClick={() => setEditing(a)}>Edit</button><button className="link" onClick={() => run(async () => { await api(`addresses/${a.id}`, { method: "DELETE" }); await loadAddresses(); })}>Delete</button></div>
              </div>
            ))}
          </div>
          {editing ? (
            <form className="panel space-y-3" onSubmit={(e) => { e.preventDefault(); run(async () => { await api(editing.id ? `addresses/${editing.id}` : "addresses", { method: editing.id ? "PATCH" : "POST", body: editing }); setEditing(null); await loadAddresses(); }, "Address saved"); }}>
              <AddressFields value={editing} onChange={setEditing} />
              <label className="flex gap-2 text-sm"><input type="checkbox" checked={!!editing.is_default} onChange={(e) => setEditing({ ...editing, is_default: e.target.checked })} />Make default</label>
              <button className="btn">Save</button> <button type="button" className="link text-sm" onClick={() => setEditing(null)}>Cancel</button>
            </form>
          ) : <button className="btn-line" onClick={() => setEditing(emptyAddress)}>Add address</button>}
        </div>
      )}
      {tab === "Profile" && (
        <div className="grid gap-6 md:grid-cols-2">
          <form className="panel space-y-3" onSubmit={(e) => { e.preventDefault(); run(async () => { await api("account/profile", { method: "PATCH", body: profile }); await refresh(); }, "Profile saved"); }}>
            <p className="text-sm text-muted">{user.email ?? user.phone}</p>
            <label className="label">First name<input className="input mt-1" value={profile.first_name} onChange={(e) => setProfile({ ...profile, first_name: e.target.value })} /></label>
            <label className="label">Last name<input className="input mt-1" value={profile.last_name} onChange={(e) => setProfile({ ...profile, last_name: e.target.value })} /></label>
            <label className="flex gap-2 text-sm"><input type="checkbox" checked={profile.marketing_consent} onChange={(e) => setProfile({ ...profile, marketing_consent: e.target.checked })} />News and offers</label>
            <button className="btn">Save profile</button>
          </form>
          <form className="panel space-y-3" onSubmit={(e) => { e.preventDefault(); run(async () => { await api("auth/password/change", { body: pw }); setPw({ current: "", password: "" }); }, "Password updated"); }}>
            <h3>Change password</h3>
            <label className="label">Current password<input type="password" className="input mt-1" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} autoComplete="current-password" /></label>
            <label className="label">New password<input type="password" required className="input mt-1" value={pw.password} onChange={(e) => setPw({ ...pw, password: e.target.value })} autoComplete="new-password" /></label>
            <button className="btn">Update password</button>
          </form>
        </div>
      )}
    </div>
  );
}
