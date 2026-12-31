"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Pager, Table } from "@/components/admin/resource";
import { api } from "@/lib/api";
import { inr, title, when } from "@/lib/format";
import type { Page } from "@/lib/types";

type Row = { number: string; customer: string; phone: string; total: string; status: string; payment_status: string; shipment_status: string; created_at: string };
const STATUSES = ["pending_payment", "confirmed", "processing", "packed", "shipped", "out_for_delivery", "delivered", "cancelled", "return_requested", "returned", "refunded"];

export default function Orders() {
  const [f, setF] = useState({ q: "", status: "", from: "", to: "" });
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Page<Row> | null>(null);
  const query = new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString();
  useEffect(() => { api<Page<Row>>(`admin/orders?page=${page}&page_size=25&${query}`).then(setData); }, [query, page]);
  const set = (k: keyof typeof f, v: string) => { setF({ ...f, [k]: v }); setPage(1); };
  return (
    <>
      <h1>Orders</h1>
      <div className="flex flex-wrap gap-2">
        <input className="input !w-64" placeholder="Number, name, email, mobile" aria-label="Search orders" value={f.q} onChange={(e) => set("q", e.target.value)} />
        <select className="input !w-48" aria-label="Status" value={f.status} onChange={(e) => set("status", e.target.value)}><option value="">All statuses</option>{STATUSES.map((s) => <option key={s} value={s}>{title(s)}</option>)}</select>
        <input type="date" className="input !w-40" aria-label="From date" value={f.from} onChange={(e) => set("from", e.target.value)} />
        <input type="date" className="input !w-40" aria-label="To date" value={f.to} onChange={(e) => set("to", e.target.value)} />
        <a className="btn-line" href={`/api/admin/orders/export?${query}`}>Export CSV</a>
      </div>
      <Table head={["Order", "Customer", "Total", "Status", "Payment", "Shipment", "Placed"]} rows={(data?.results ?? []).map((o) => [
        <Link key="n" className="link" href={`/admin/orders/${o.number}`}>{o.number}</Link>, <span key="c">{o.customer}<br />{o.phone}</span>, inr(o.total), title(o.status), title(o.payment_status), title(o.shipment_status), when(o.created_at),
      ])} />
      <Pager page={page} data={data} go={setPage} />
    </>
  );
}
