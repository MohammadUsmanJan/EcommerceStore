import Link from "next/link";
import { get } from "@/lib/server";
import type { Card, Page } from "@/lib/types";
import { Filters, type Facets } from "./filters";
import { Grid } from "./product-card";

export type Query = Record<string, string | string[] | undefined>;

export async function Catalogue({ heading, intro, query, fixed = {}, path }: { heading: string; intro?: string; query: Query; fixed?: Record<string, string>; path: string }) {
  const user = Object.fromEntries(Object.entries(query).filter(([, v]) => typeof v === "string")) as Record<string, string>;
  const params = new URLSearchParams({ ...user, ...fixed });
  const [data, facets] = await Promise.all([
    get<Page<Card>>(`products?${params}`),
    get<Facets>(`products/facets?${fixed.category ? `category=${encodeURIComponent(fixed.category)}` : ""}`),
  ]);
  const page = Number(user.page || 1);
  const pages = Math.ceil(data.count / 12);
  const link = (n: number) => `${path}?${new URLSearchParams({ ...user, page: String(n) })}`;
  return (
    <div className="wrap py-10">
      <header className="mb-8 text-center">
        <h1>{user.q ? `Results for “${user.q}”` : heading}</h1>
        {intro && <p className="mt-2 text-muted">{intro}</p>}
        <p className="mt-1 text-sm text-muted">{data.count} {data.count === 1 ? "piece" : "pieces"}</p>
      </header>
      <div className="grid gap-8 lg:grid-cols-[15rem_1fr]">
        <Filters facets={facets} showCategory={!fixed.category} />
        <div>
          {data.results.length ? (
            <div className="[&>div]:lg:grid-cols-3"><Grid items={data.results} /></div>
          ) : (
            <p className="panel text-center">Nothing matches those filters. <Link className="link" href={path}>Clear them</Link>.</p>
          )}
          {pages > 1 && (
            <nav aria-label="Pagination" className="mt-10 flex justify-center gap-2">
              {Array.from({ length: pages }, (_, i) => i + 1).map((n) => (
                <Link key={n} href={link(n)} aria-current={n === page ? "page" : undefined} className={`border px-3 py-1 text-sm ${n === page ? "bg-charcoal text-ivory" : "border-charcoal/20"}`}>{n}</Link>
              ))}
            </nav>
          )}
        </div>
      </div>
    </div>
  );
}
