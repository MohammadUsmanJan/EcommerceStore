"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { title, when } from "@/lib/format";
import type { Page } from "@/lib/types";
import { useStore } from "../store";

export type Field = {
  name: string; label?: string; type?: "text" | "number" | "textarea" | "checkbox" | "select" | "file" | "datetime" | "color" | "multi";
  options?: { value: string | number; label: string }[]; required?: boolean;
};
export type Row = Record<string, unknown> & { id: number };

/** Loads every page of an admin list, for dropdowns. */
export async function all<T>(path: string) {
  const out: T[] = [];
  for (let page = 1; page < 30; page++) {
    const r = await api<Page<T>>(`admin/${path}?page_size=100&page=${page}`);
    out.push(...r.results);
    if (!r.next) break;
  }
  return out;
}

const local = (v: unknown) => {
  if (!v) return "";
  const d = new Date(String(v));
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
};

export function Form({ fields, initial, onSave, onCancel }: { fields: Field[]; initial: Record<string, unknown>; onSave: (body: unknown) => Promise<void>; onCancel?: () => void }) {
  const [v, setV] = useState<Record<string, unknown>>(initial);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => setV(initial), [initial]);
  const set = (k: string, value: unknown) => setV((cur) => ({ ...cur, [k]: value }));

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError(""); setBusy(true);
    const hasFile = fields.some((f) => f.type === "file" && v[f.name] instanceof File);
    const body: Record<string, unknown> = {};
    for (const f of fields) {
      let x = v[f.name];
      if (f.type === "file") { if (x instanceof File) body[f.name] = x; continue; }
      if (f.type === "datetime") x = x ? new Date(String(x)).toISOString() : null;
      if ((f.type === "number" || f.type === "select") && (x === "" || x === undefined)) x = null;
      if (f.type === "checkbox") x = !!x;
      if (x !== undefined) body[f.name] = x;
    }
    try {
      if (hasFile) {
        const fd = new FormData();
        Object.entries(body).forEach(([k, x]) => (Array.isArray(x) ? x.forEach((i) => fd.append(k, String(i))) : x !== null && fd.append(k, x as string | Blob)));
        await onSave(fd);
      } else await onSave(body);
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  return (
    <form onSubmit={submit} className="panel grid gap-3 sm:grid-cols-2">
      {fields.map((f) => {
        const label = f.label ?? title(f.name);
        const value = v[f.name];
        if (f.type === "checkbox") return <label key={f.name} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!!value} onChange={(e) => set(f.name, e.target.checked)} />{label}</label>;
        return (
          <label key={f.name} className={`label ${f.type === "textarea" ? "sm:col-span-2" : ""}`}>{label}
            {f.type === "textarea" ? <textarea className="input mt-1" rows={3} required={f.required} value={String(value ?? "")} onChange={(e) => set(f.name, e.target.value)} />
              : f.type === "select" ? (
                <select className="input mt-1" required={f.required} value={String(value ?? "")} onChange={(e) => set(f.name, e.target.value)}>
                  <option value="">—</option>{f.options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                </select>
              ) : f.type === "multi" ? (
                <select multiple className="input mt-1" value={((value as number[]) ?? []).map(String)} onChange={(e) => set(f.name, Array.from(e.target.selectedOptions, (o) => Number(o.value)))}>
                  {f.options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                </select>
              ) : f.type === "file" ? <input type="file" accept="image/*" className="input mt-1" required={f.required && !initial.id} onChange={(e) => set(f.name, e.target.files?.[0])} />
              : <input className="input mt-1" type={f.type === "datetime" ? "datetime-local" : f.type ?? "text"} step={f.type === "number" ? "any" : undefined} required={f.required}
                  value={f.type === "datetime" ? local(value) : String(value ?? "")} onChange={(e) => set(f.name, e.target.value)} />}
          </label>
        );
      })}
      {error && <p className="error sm:col-span-2" role="alert">{error}</p>}
      <div className="flex gap-3 sm:col-span-2"><button className="btn" disabled={busy}>Save</button>{onCancel && <button type="button" className="link text-sm" onClick={onCancel}>Cancel</button>}</div>
    </form>
  );
}

export function cell(v: unknown) {
  if (typeof v === "boolean") return v ? "Yes" : "No";
  if (v === null || v === undefined || v === "") return "—";
  if (typeof v === "string" && /^\d{4}-\d\d-\d\dT/.test(v)) return when(v);
  return String(v);
}

export function Table({ head, rows }: { head: string[]; rows: (React.ReactNode[])[] }) {
  return (
    <div className="panel overflow-x-auto !p-0">
      <table className="w-full text-left text-sm">
        <thead><tr className="border-b border-charcoal/15">{head.map((h) => <th key={h} className="p-3 text-xs font-medium uppercase tracking-wider text-muted">{h}</th>)}</tr></thead>
        <tbody>
          {rows.length === 0 && <tr><td className="p-3 text-muted" colSpan={head.length}>Nothing here yet.</td></tr>}
          {rows.map((r, i) => <tr key={i} className="border-b border-charcoal/5">{r.map((c, n) => <td key={n} className="p-3 align-top">{c}</td>)}</tr>)}
        </tbody>
      </table>
    </div>
  );
}

export function Pager({ page, data, go }: { page: number; data: Page<unknown> | null; go: (n: number) => void }) {
  if (!data || (!data.next && !data.previous)) return null;
  return <div className="flex items-center gap-3 text-sm"><button className="btn-line" disabled={!data.previous} onClick={() => go(page - 1)}>Previous</button><span>Page {page} · {data.count} total</span><button className="btn-line" disabled={!data.next} onClick={() => go(page + 1)}>Next</button></div>;
}

/** Generic list, create, edit and delete for one admin endpoint. */
export function Resource({ heading, path, columns, fields, canCreate = true, canDelete = true, defaults = {}, query = "" }:
  { heading: string; path: string; columns: string[]; fields: Field[]; canCreate?: boolean; canDelete?: boolean; defaults?: Record<string, unknown>; query?: string }) {
  const { toast } = useStore();
  const [data, setData] = useState<Page<Row> | null>(null);
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [editing, setEditing] = useState<Record<string, unknown> | null>(null);
  const load = useCallback(() => api<Page<Row>>(`admin/${path}?page=${page}&page_size=20&q=${encodeURIComponent(q)}${query}`).then(setData).catch((e) => toast(e.message)), [path, page, q, query, toast]);
  useEffect(() => { load(); }, [load]);

  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2>{heading}</h2>
        <div className="flex gap-2">
          <input className="input !w-48" placeholder="Search" aria-label={`Search ${heading}`} value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
          {canCreate && <button className="btn" onClick={() => setEditing({ ...defaults })}>New</button>}
        </div>
      </div>
      {editing && <Form key={String(editing.id ?? "new")} fields={fields} initial={editing} onCancel={() => setEditing(null)} onSave={async (body) => {
        await api(`admin/${path}${editing.id ? `/${editing.id}` : ""}`, { method: editing.id ? "PATCH" : "POST", body });
        setEditing(null); toast("Saved"); await load();
      }} />}
      <Table head={[...columns.map(title), ""]} rows={(data?.results ?? []).map((r) => [
        ...columns.map((c) => cell(r[c])),
        <span key="a" className="flex gap-3">
          {fields.length > 0 && <button className="link" onClick={() => setEditing(r)}>Edit</button>}
          {canDelete && <button className="link" onClick={async () => { if (!confirm("Delete this?")) return; try { await api(`admin/${path}/${r.id}`, { method: "DELETE" }); await load(); } catch (e) { toast((e as Error).message); } }}>Delete</button>}
        </span>,
      ])} />
      <Pager page={page} data={data} go={setPage} />
    </section>
  );
}
