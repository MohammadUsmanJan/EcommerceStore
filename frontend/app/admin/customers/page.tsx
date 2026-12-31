"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Pager, Table } from "@/components/admin/resource";
import { useStore } from "@/components/store";
import { api } from "@/lib/api";
import { day, inr, title } from "@/lib/format";
import type { Page } from "@/lib/types";

type Customer = { id: number; email: string | null; phone: string | null; first_name: string; last_name: string; is_active: boolean; date_joined: string; order_count: number; spent: string | null };
type Order = { number: string; total: string; status: string; created_at: string };

export default function Customers() {
  const { toast } = useStore();
  const [data, setData] = useState<Page<Customer> | null>(null);
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [repeat, setRepeat] = useState(false);
  const [open, setOpen] = useState<{ c: Customer; orders: Order[] } | null>(null);
  const load = useCallback(() => api<Page<Customer>>(`admin/customers?page=${page}&q=${encodeURIComponent(q)}${repeat ? "&repeat=1" : ""}`).then(setData), [page, q, repeat]);
  useEffect(() => { load(); }, [load]);
  return (
    <>
      <h1>Customers</h1>
      <div className="flex flex-wrap items-center gap-3">
        <input className="input !w-64" placeholder="Name, email, mobile" aria-label="Search customers" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        <label className="flex gap-2 text-sm"><input type="checkbox" checked={repeat} onChange={(e) => { setRepeat(e.target.checked); setPage(1); }} />Repeat customers only</label>
      </div>
      {open && (
        <div className="panel">
          <div className="flex justify-between"><h3>Purchases by {open.c.email ?? open.c.phone}</h3><button className="link" onClick={() => setOpen(null)}>Close</button></div>
          {open.orders.map((o) => <p key={o.number} className="text-sm"><Link className="link" href={`/admin/orders/${o.number}`}>{o.number}</Link> · {day(o.created_at)} · {inr(o.total)} · {title(o.status)}</p>)}
          {!open.orders.length && <p className="text-sm">No orders.</p>}
        </div>
      )}
      <Table head={["Name", "Contact", "Orders", "Spent", "Joined", "Account", ""]} rows={(data?.results ?? []).map((c) => [
        `${c.first_name} ${c.last_name}`.trim() || "—", c.email ?? c.phone, <span key="o">{c.order_count}{c.order_count > 1 && <em className="ml-1 text-gold">repeat</em>}</span>, inr(c.spent ?? 0), day(c.date_joined), c.is_active ? "Active" : "Disabled",
        <span key="a" className="flex gap-3">
          <button className="link" onClick={async () => setOpen({ c, orders: (await api<Page<Order>>(`admin/orders?customer=${c.id}&page_size=100`)).results })}>History</button>
          <button className="link" onClick={async () => { try { await api(`admin/customers/${c.id}`, { method: "PATCH", body: { is_active: !c.is_active } }); await load(); } catch (e) { toast((e as Error).message); } }}>{c.is_active ? "Disable" : "Enable"}</button>
        </span>,
      ])} />
      <Pager page={page} data={data} go={setPage} />
    </>
  );
}
