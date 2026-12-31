import type { MetadataRoute } from "next";
import { get } from "@/lib/server";
import { SITE_URL } from "@/lib/format";
import type { Card, Category, Collection, Page } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const products: Card[] = [];
  for (let page = 1; page <= 50; page++) {
    const res = await get<Page<Card>>(`products?page_size=100&page=${page}`);
    products.push(...res.results);
    if (!res.next) break;
  }
  const [cats, cols] = await Promise.all([get<Category[]>("categories"), get<Collection[]>("collections")]);
  return [
    "", "/shop", "/about", "/craftsmanship", "/contact", "/faq", "/care", "/shipping-policy", "/returns-policy", "/privacy", "/terms",
    ...cats.map((c) => `/category/${c.slug}`), ...cols.map((c) => `/collections/${c.slug}`), ...products.map((p) => `/products/${p.slug}`),
  ].map((path) => ({ url: SITE_URL + path }));
}
