"use client";

import { useCallback, useEffect, useState } from "react";
import { Pager, Table } from "@/components/admin/resource";
import { useStore } from "@/components/store";
import { api } from "@/lib/api";
import { title, when } from "@/lib/format";
import type { Page } from "@/lib/types";

type Inv = { id: number; variant: number; sku: string; product: string; option: string; on_hand: number; reserved: number; available: number; low_stock_threshold: number };
type Move = { id: number; sku: string; kind: string; on_hand_change: number; reserved_change: number; note: string; order: string | null; created_at: string };

export default function Inventory() {
  const { toast } = useStore();
  const [data, setData] = useState<Page<Inv> | null>(null);
  const [history, setHistory] = useState<Move[]>([]);
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [low, setLow] = useState(false);
  const load = useCallback(async () => {
    setData(await api<Page<Inv>>(`admin/inventory?page=${page}&page_size=25&q=${encodeURIComponent(q)}${low ? "&low=1" : ""}`));
    setHistory(await api<Move[]>("admin/inventory/history"));
  }, [page, q, low]);
  useEffect(() => { load(); }, [load]);
  const run = async (fn: () => Promise<unknown>) => { try { await fn(); await load(); } catch (e) { toast((e as Error).message); } };

  return (
    <>
      <h1>Inventory</h1>
      <div className="flex flex-wrap items-center gap-3">
        <input className="input !w-56" placeholder="SKU or product" aria-label="Search stock" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        <label className="flex gap-2 text-sm"><input type="checkbox" checked={low} onChange={(e) => { setLow(e.target.checked); setPage(1); }} />Low stock only</label>
      </div>
      <Table head={["SKU", "Product", "On hand", "Held", "Available", "Alert at", ""]} rows={(data?.results ?? []).map((i) => [
        i.sku, `${i.product} (${i.option})`, i.on_hand, i.reserved, <span key="a" className={i.available <= i.low_stock_threshold ? "text-red-800" : ""}>{i.available}</span>,
        <input key="t" type="number" min="0" aria-label="Low stock threshold" className="input !w-20" defaultValue={i.low_stock_threshold} onBlur={(e) => Number(e.target.value) !== i.low_stock_threshold && run(() => api(`admin/inventory/${i.id}`, { method: "PATCH", body: { low_stock_threshold: Number(e.target.value) } }))} />,
        <button key="b" className="link" onClick={() => {
          const delta = prompt(`Change stock of ${i.sku} by (use a minus sign to reduce)`);
          if (!delta) return;
          const note = prompt("Reason");
          if (note) run(() => api(`admin/inventory/${i.id}/adjust`, { body: { delta: Number(delta), note } }));
        }}>Adjust</button>,
      ])} />
      <Pager page={page} data={data} go={setPage} />
      <h2>Recent stock movements</h2>
      <Table head={["When", "SKU", "Type", "On hand", "Held", "Order", "Note"]} rows={history.slice(0, 50).map((m) => [when(m.created_at), m.sku, title(m.kind), m.on_hand_change, m.reserved_change, m.order ?? "—", m.note])} />
    </>
  );
}
