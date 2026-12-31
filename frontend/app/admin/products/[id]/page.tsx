"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Form, Table, all, type Field, type Row } from "@/components/admin/resource";
import { useStore } from "@/components/store";
import { api } from "@/lib/api";
import { inr } from "@/lib/format";
import type { Category } from "@/lib/types";

type Variant = Row & { sku: string; colour: string; design: string; price: string; compare_at_price: string | null; on_hand: number; is_active: boolean };
type Product = Row & { name: string; slug: string; status: string; variants: Variant[]; images: (Row & { image: string; alt: string; colour: string; position: number })[] };

export default function EditProduct() {
  const { id } = useParams<{ id: string }>();
  const { toast } = useStore();
  const [p, setP] = useState<Product | null>(null);
  const [cats, setCats] = useState<Category[]>([]);
  const [cols, setCols] = useState<Category[]>([]);
  const [variant, setVariant] = useState<Record<string, unknown> | null>(null);
  const [imageKey, setImageKey] = useState(0);
  const load = useCallback(() => api<Product>(`admin/products/${id}`).then(setP).catch((e) => toast(e.message)), [id, toast]);
  useEffect(() => { load(); all<Category>("categories").then(setCats); all<Category>("collections").then(setCols); }, [load]);
  if (!p) return <p>Loading…</p>;

  const opts = (list: Category[]) => list.map((c) => ({ value: c.id, label: c.name }));
  const fields: Field[] = [
    { name: "name", required: true }, { name: "slug", label: "URL slug", required: true },
    { name: "category", type: "select", options: opts(cats), required: true }, { name: "collections", type: "multi", options: opts(cols) },
    { name: "status", type: "select", required: true, options: ["draft", "published", "archived"].map((s) => ({ value: s, label: s })) }, { name: "is_featured", label: "Featured", type: "checkbox" },
    { name: "material" }, { name: "pattern" }, { name: "dimensions" }, { name: "weight_grams", type: "number" }, { name: "origin" }, { name: "hsn_code", label: "HSN code" },
    { name: "description", type: "textarea" }, { name: "craftsmanship", type: "textarea" }, { name: "care", type: "textarea" },
    { name: "seo_title", label: "SEO title" }, { name: "seo_description", label: "SEO description" },
  ];
  const variantFields: Field[] = [
    { name: "sku", label: "SKU", required: true }, { name: "colour", required: true }, { name: "colour_hex", type: "color" }, { name: "design" },
    { name: "price", label: "Selling price (₹, GST incl.)", type: "number", required: true }, { name: "compare_at_price", label: "Original price (for discount)", type: "number" },
    { name: "is_active", label: "On sale", type: "checkbox" }, ...(variant?.id ? [] : [{ name: "initial_stock", label: "Opening stock", type: "number" } as Field]),
  ];
  const remove = async (path: string) => { if (!confirm("Delete this?")) return; try { await api(path, { method: "DELETE" }); await load(); } catch (e) { toast((e as Error).message); } };

  return (
    <>
      <h1>{p.name}</h1>
      {p.status === "published" && <Link className="link text-sm" href={`/products/${p.slug}`}>View in store</Link>}
      <Form fields={fields} initial={p} onSave={async (body) => { await api(`admin/products/${id}`, { method: "PATCH", body }); toast("Saved"); await load(); }} />

      <div className="flex justify-between"><h2>Variants</h2><button className="btn" onClick={() => setVariant({ is_active: true, colour_hex: "#888888" })}>Add variant</button></div>
      {variant && <Form key={String(variant.id ?? "new")} fields={variantFields} initial={variant} onCancel={() => setVariant(null)} onSave={async (body) => {
        await api(`admin/variants${variant.id ? `/${variant.id}` : ""}`, { method: variant.id ? "PATCH" : "POST", body: { ...(body as object), product: p.id } });
        setVariant(null); await load();
      }} />}
      <Table head={["SKU", "Option", "Price", "Original", "Stock", "On sale", ""]} rows={p.variants.map((v) => [
        v.sku, `${v.colour} ${v.design}`, inr(v.price), v.compare_at_price ? inr(v.compare_at_price) : "—", v.on_hand, v.is_active ? "Yes" : "No",
        <span key="a" className="flex gap-3"><button className="link" onClick={() => setVariant(v)}>Edit</button><button className="link" onClick={() => remove(`admin/variants/${v.id}`)}>Delete</button></span>,
      ])} />

      <h2>Images</h2>
      <div className="flex flex-wrap gap-3">
        {p.images.map((i) => <figure key={i.id} className="w-32 text-xs"><img src={i.image} alt={i.alt} className="aspect-[4/5] w-full object-cover" /><figcaption>{i.colour || "All colours"} · #{i.position} <button className="link" onClick={() => remove(`admin/images/${i.id}`)}>Delete</button></figcaption></figure>)}
      </div>
      <Form key={imageKey} fields={[{ name: "image", type: "file", required: true }, { name: "alt", label: "Description (alt text)" }, { name: "colour", label: "Colour (matches a variant)" }, { name: "position", type: "number" }]} initial={NEW_IMAGE}
        onSave={async (body) => {
          if (!(body instanceof FormData)) throw new Error("Choose an image first.");
          body.append("product", String(p.id));
          await api("admin/images", { method: "POST", body }); setImageKey((k) => k + 1); await load();
        }} />
    </>
  );
}

const NEW_IMAGE = { position: 0 };
