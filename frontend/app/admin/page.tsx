"use client";

import { useEffect, useState } from "react";
import { Table } from "@/components/admin/resource";
import { api } from "@/lib/api";
import { day, inr } from "@/lib/format";

type Stats = {
  revenue: string; orders: number; customers: number; average_order_value: string; pending_orders: number; cancelled_orders: number; refunded_orders: number; low_stock_count: number;
  series: { date: string; revenue: string; orders: number }[]; best_sellers: { name: string; units: number; revenue: string }[];
  by_category: { category: string; revenue: string }[]; low_stock: { sku: string; product: string; available: number }[];
};

export default function Dashboard() {
  const [period, setPeriod] = useState<"day" | "week" | "month">("day");
  const [s, setS] = useState<Stats | null>(null);
  useEffect(() => { api<Stats>(`admin/analytics?period=${period}`).then(setS); }, [period]);
  if (!s) return <p>Loading…</p>;
  const max = Math.max(1, ...s.series.map((p) => Number(p.revenue)));
  const catMax = Math.max(1, ...s.by_category.map((c) => Number(c.revenue)));
  const cards: [string, string | number][] = [["Total revenue", inr(s.revenue)], ["Orders", s.orders], ["Customers", s.customers], ["Average order value", inr(s.average_order_value)], ["Pending orders", s.pending_orders], ["Low-stock variants", s.low_stock_count], ["Cancelled orders", s.cancelled_orders], ["Refunded orders", s.refunded_orders]];
  return (
    <>
      <h1>Dashboard</h1>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{cards.map(([l, v]) => <div key={l} className="panel"><p className="label">{l}</p><p className="font-serif text-3xl">{v}</p></div>)}</div>
      <section className="panel">
        <div className="mb-4 flex items-center justify-between">
          <h3>Sales</h3>
          <select aria-label="Period" className="input !w-36" value={period} onChange={(e) => setPeriod(e.target.value as typeof period)}><option value="day">Daily</option><option value="week">Weekly</option><option value="month">Monthly</option></select>
        </div>
        {s.series.length === 0 ? <p className="text-muted">No sales in this period.</p> : (
          <div className="flex h-48 items-end gap-1 overflow-x-auto">
            {s.series.map((p) => (
              <div key={p.date} className="flex h-full min-w-6 max-w-16 flex-1 flex-col justify-end text-center" title={`${day(p.date)}: ${inr(p.revenue)}, ${p.orders} orders`}>
                <div className="bg-earth" style={{ height: `${(Number(p.revenue) / max) * 85}%` }} />
                <span className="mt-1 text-[10px] text-muted">{p.date.slice(5)}</span>
              </div>
            ))}
          </div>
        )}
      </section>
      <div className="grid gap-6 lg:grid-cols-2">
        <section><h3 className="mb-2">Best sellers</h3><Table head={["Product", "Units", "Revenue"]} rows={s.best_sellers.map((b) => [b.name, b.units, inr(b.revenue)])} /></section>
        <section className="panel"><h3 className="mb-3">Revenue by category</h3>{s.by_category.map((c) => <div key={c.category} className="mb-3 text-sm"><p className="flex justify-between"><span>{c.category}</span><span>{inr(c.revenue)}</span></p><div className="h-2 bg-gold" style={{ width: `${(Number(c.revenue) / catMax) * 100}%` }} /></div>)}</section>
        <section><h3 className="mb-2">Low stock</h3><Table head={["SKU", "Product", "Available"]} rows={s.low_stock.map((l) => [l.sku, l.product, l.available])} /></section>
      </div>
    </>
  );
}
