"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Pager, Table, all } from "@/components/admin/resource";
import { useStore } from "@/components/store";
import { api } from "@/lib/api";
import { title } from "@/lib/format";
import type { Category, Page } from "@/lib/types";

type Row = { id: number; name: string; category_name: string; status: string; is_featured: boolean; sales_count: number; variants: { on_hand: number }[] };

export default function Products() {
  const { toast } = useStore();
  const router = useRouter();
  const [data, setData] = useState<Page<Row> | null>(null);
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [cats, setCats] = useState<Category[]>([]);
  const [fresh, setFresh] = useState({ name: "", category: "" });
  const [errors, setErrors] = useState("");
  const load = useCallback(() => api<Page<Row>>(`admin/products?page=${page}&page_size=20&status=${status}&q=${encodeURIComponent(q)}`).then(setData), [page, q, status]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { all<Category>("categories").then(setCats); }, []);

  return (
    <>
      <h1>Products</h1>
      <form className="panel flex flex-wrap items-end gap-2" onSubmit={async (e) => {
        e.preventDefault();
        try { const p = await api<{ id: number }>("admin/products", { body: fresh }); router.push(`/admin/products/${p.id}`); }
        catch (err) { toast((err as Error).message); }
      }}>
        <label className="label">New product name<input className="input mt-1" required value={fresh.name} onChange={(e) => setFresh({ ...fresh, name: e.target.value })} /></label>
        <label className="label">Category<select className="input mt-1" required value={fresh.category} onChange={(e) => setFresh({ ...fresh, category: e.target.value })}><option value="">Choose</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        <button className="btn">Create draft</button>
      </form>
      <div className="flex flex-wrap items-center gap-2">
        <input className="input !w-56" placeholder="Name or SKU" aria-label="Search products" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        <select className="input !w-40" aria-label="Status" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}><option value="">All</option><option value="draft">Draft</option><option value="published">Published</option><option value="archived">Archived</option></select>
        <a className="btn-line" href="/api/admin/products/export">Export CSV</a>
        <label className="btn-line cursor-pointer">Import CSV<input type="file" accept=".csv" className="sr-only" onChange={async (e) => {
          const file = e.target.files?.[0]; e.target.value = "";
          if (!file) return;
          const body = new FormData(); body.append("file", file);
          setErrors("");
          try { const r = await api<{ imported: number }>("admin/products/import", { method: "POST", body }); toast(`Imported ${r.imported} rows`); load(); }
          catch (err) { setErrors((err as Error).message); }
        }} /></label>
      </div>
      {errors && <p className="error">{errors}</p>}
      <Table head={["Name", "Category", "Status", "Featured", "Stock", "Sold"]} rows={(data?.results ?? []).map((p) => [
        <Link key="n" className="link" href={`/admin/products/${p.id}`}>{p.name}</Link>, p.category_name, title(p.status), p.is_featured ? "Yes" : "No", p.variants.reduce((n, v) => n + v.on_hand, 0), p.sales_count,
      ])} />
      <Pager page={page} data={data} go={setPage} />
    </>
  );
}
