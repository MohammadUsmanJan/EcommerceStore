import { Grid } from "@/components/product-card";
import { ProductView, Reviews } from "@/components/product-view";
import { SITE_URL } from "@/lib/format";
import { get, getConfig } from "@/lib/server";
import type { Product } from "@/lib/types";

type Props = { params: Promise<{ slug: string }> };
const load = async (params: Props["params"]) => get<Product>(`products/${encodeURIComponent((await params).slug)}`);

export async function generateMetadata({ params }: Props) {
  const p = await load(params);
  const title = p.seo_title || p.name;
  const description = p.seo_description || p.description.slice(0, 160);
  return { title, description, alternates: { canonical: `/products/${p.slug}` }, openGraph: { title, description, images: p.images[0] ? [p.images[0].url] : [] } };
}

export default async function ProductPage({ params }: Props) {
  const [p, config] = await Promise.all([load(params), getConfig()]);
  const jsonLd = {
    "@context": "https://schema.org", "@type": "Product", name: p.name, description: p.description,
    image: p.images.map((i) => new URL(i.url, SITE_URL).href), sku: p.variants[0]?.sku, material: p.material,
    brand: { "@type": "Brand", name: config.store_name },
    offers: p.variants.map((v) => ({ "@type": "Offer", sku: v.sku, priceCurrency: "INR", price: v.price, url: `${SITE_URL}/products/${p.slug}`, availability: `https://schema.org/${v.available ? "InStock" : "OutOfStock"}` })),
    ...(p.rating_count ? { aggregateRating: { "@type": "AggregateRating", ratingValue: p.rating_avg, reviewCount: p.rating_count } } : {}),
  };
  return (
    <div className="wrap py-8">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c") }} />
      <ProductView key={p.id} p={p} returnDays={config.return_window_days} />
      <Reviews p={p} />
      {p.related.length > 0 && <section className="mt-16"><h2 className="mb-6">You may also like</h2><Grid items={p.related} /></section>}
    </div>
  );
}
