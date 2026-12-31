import Link from "next/link";
import { Newsletter } from "@/components/newsletter";
import { Grid } from "@/components/product-card";
import { get, getConfig } from "@/lib/server";
import type { Card, Home } from "@/lib/types";

function Section({ eyebrow, heading, children }: { eyebrow: string; heading: string; children: React.ReactNode }) {
  return (
    <section className="wrap pt-20">
      <div className="mb-8 text-center"><p className="eyebrow">{eyebrow}</p><h2>{heading}</h2></div>
      {children}
    </section>
  );
}

const Products = ({ eyebrow, heading, items }: { eyebrow: string; heading: string; items: Card[] }) =>
  items.length ? <Section eyebrow={eyebrow} heading={heading}><Grid items={items} /></Section> : null;

export default async function HomePage() {
  const [home, config] = await Promise.all([get<Home>("home"), getConfig()]);
  const hero = home.banners.find((b) => b.placement === "hero");
  const promos = home.banners.filter((b) => b.placement === "promo");
  return (
    <>
      <section className="relative flex min-h-[68vh] items-center justify-center overflow-hidden bg-earth text-center text-ivory">
        {hero?.image && <img src={hero.image} alt="" fetchPriority="high" className="absolute inset-0 h-full w-full object-cover" />}
        <div className="absolute inset-0 bg-charcoal/55" />
        <div className="fade-up relative px-6">
          <p className="eyebrow !text-beige">Stoles · Shawls · Ghutras</p>
          <h1 className="my-4 text-5xl sm:text-7xl">{hero?.title ?? config.store_name}</h1>
          <p className="mx-auto mb-8 max-w-xl">{hero?.subtitle}</p>
          <Link href={hero?.link ?? "/shop"} className="btn !bg-ivory !text-charcoal">{hero?.cta_text || "Shop now"}</Link>
        </div>
      </section>

      <Section eyebrow="Shop by category" heading="Three crafts, one house">
        <div className="grid gap-4 md:grid-cols-3">
          {home.categories.map((c) => (
            <Link key={c.id} href={`/category/${c.slug}`} className="group relative block overflow-hidden bg-beige">
              {c.image && <img src={c.image} alt="" loading="lazy" className="aspect-[4/5] w-full object-cover transition-transform duration-700 group-hover:scale-105" />}
              <div className="absolute inset-x-4 bottom-4 bg-ivory/95 p-4 text-center"><h3 className="text-2xl">{c.name}</h3><p className="text-sm text-muted">{c.description}</p></div>
            </Link>
          ))}
        </div>
      </Section>

      <Products eyebrow="Just off the loom" heading="New arrivals" items={home.new_arrivals} />

      {promos.map((b) => (
        <section key={b.id} className="relative mt-20 overflow-hidden bg-charcoal py-20 text-center text-ivory">
          {b.image && <img src={b.image} alt="" loading="lazy" className="absolute inset-0 h-full w-full object-cover opacity-40" />}
          <div className="relative px-6"><p className="eyebrow !text-beige">Offer</p><h2>{b.title}</h2><p className="my-4">{b.subtitle}</p><Link href={b.link} className="btn !bg-ivory !text-charcoal">{b.cta_text || "Shop"}</Link></div>
        </section>
      ))}

      <Products eyebrow="Most loved" heading="Best sellers" items={home.best_sellers} />
      <Products eyebrow="Our picks" heading="Featured pieces" items={home.featured} />

      {home.collections.length > 0 && (
        <Section eyebrow="Collections" heading="Featured and seasonal">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {home.collections.map((c) => (
              <Link key={c.id} href={`/collections/${c.slug}`} className="group">
                <div className="overflow-hidden bg-beige">{c.image && <img src={c.image} alt="" loading="lazy" className="aspect-[4/5] w-full object-cover transition-transform duration-700 group-hover:scale-105" />}</div>
                <h3 className="mt-3">{c.name}</h3><p className="text-sm text-muted">{c.description}</p>
              </Link>
            ))}
          </div>
        </Section>
      )}

      <section className="mt-20 bg-beige">
        <div className="wrap max-w-3xl py-16 text-center">
          <p className="eyebrow">Our story</p><h2>Craft, heritage and honest fabric</h2>
          <p className="my-5 leading-relaxed">From Kashmiri needlework to Banarasi looms and the crisp checks of the ghutra, we care about where cloth comes from, what it is made of and how it wears.</p>
          <Link href="/craftsmanship" className="btn-line">Our craftsmanship</Link>
        </div>
      </section>

      {home.testimonials.length > 0 && (
        <Section eyebrow="Kind words" heading="From our customers">
          <div className="grid gap-4 md:grid-cols-3">
            {home.testimonials.map((t, i) => (
              <figure key={i} className="panel text-center"><blockquote className="font-serif text-xl">“{t.quote}”</blockquote><figcaption className="mt-3 text-sm text-muted">{t.name}{t.location && `, ${t.location}`}</figcaption></figure>
            ))}
          </div>
        </Section>
      )}

      <Section eyebrow="Stay in touch" heading="Letters from the loom">
        <Newsletter />
        {config.instagram_url && <p className="mt-4 text-center text-sm"><a className="link" href={config.instagram_url} target="_blank" rel="noreferrer">Follow us on Instagram</a></p>}
      </Section>
    </>
  );
}
