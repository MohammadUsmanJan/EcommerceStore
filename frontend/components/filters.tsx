"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import type { Category } from "@/lib/types";

export type Facets = { materials: string[]; patterns: string[]; colours: { name: string; hex: string }[]; categories: Category[] };

export function Filters({ facets, showCategory }: { facets: Facets; showCategory: boolean }) {
  const params = useSearchParams();
  const router = useRouter();
  const path = usePathname();
  const [open, setOpen] = useState(false);

  const set = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value); else next.delete(key);
    next.delete("page");
    router.push(`${path}?${next}`, { scroll: false });
  };
  const toggle = (key: string, value: string) => {
    const list = params.get(key)?.split(",") ?? [];
    set(key, (list.includes(value) ? list.filter((v) => v !== value) : [...list, value]).join(","));
  };
  const group = (label: string, key: string, options: [string, string][]) => options.length > 0 && (
    <fieldset className="mb-5">
      <legend className="eyebrow mb-2">{label}</legend>
      {options.map(([value, text]) => (
        <label key={value} className="flex items-center gap-2 py-0.5 text-sm">
          <input type="checkbox" checked={params.get(key)?.split(",").includes(value) ?? false} onChange={() => toggle(key, value)} />{text}
        </label>
      ))}
    </fieldset>
  );

  return (
    <aside>
      <div className="mb-4 flex gap-2">
        <button className="btn-line !py-2 lg:hidden" aria-expanded={open} onClick={() => setOpen(!open)}>Filters</button>
        <select aria-label="Sort by" className="input" value={params.get("sort") ?? ""} onChange={(e) => set("sort", e.target.value)}>
          <option value="">Featured</option><option value="popular">Most popular</option><option value="newest">Newest</option>
          <option value="price_asc">Price: low to high</option><option value="price_desc">Price: high to low</option><option value="rating">Top rated</option>
        </select>
      </div>
      <div className={`${open ? "" : "hidden"} lg:block`}>
        {showCategory && group("Category", "category", facets.categories.map((c) => [c.slug, c.name]))}
        <form className="mb-5" key={params.toString()} onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          const next = new URLSearchParams(params);
          for (const k of ["min_price", "max_price"]) { const v = String(f.get(k)); if (v) next.set(k, v); else next.delete(k); }
          next.delete("page");
          router.push(`${path}?${next}`, { scroll: false });
        }}>
          <p className="eyebrow mb-2">Price (₹)</p>
          <div className="flex gap-2">
            <input name="min_price" type="number" min="0" placeholder="Min" aria-label="Minimum price" className="input" defaultValue={params.get("min_price") ?? ""} />
            <input name="max_price" type="number" min="0" placeholder="Max" aria-label="Maximum price" className="input" defaultValue={params.get("max_price") ?? ""} />
            <button className="btn !px-3">Go</button>
          </div>
        </form>
        {group("Colour", "colour", facets.colours.map((c) => [c.name, c.name]))}
        {group("Material", "material", facets.materials.map((m) => [m, m]))}
        {group("Pattern", "pattern", facets.patterns.map((m) => [m, m]))}
        {group("Availability", "available", [["1", "In stock only"]])}
        {params.size > 0 && <button className="link text-sm" onClick={() => router.push(path)}>Clear all</button>}
      </div>
    </aside>
  );
}
