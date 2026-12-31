import Link from "next/link";
import { Header } from "@/components/header";
import { getConfig } from "@/lib/server";

const COLS: [string, [string, string][]][] = [
  ["Shop", [["Stoles", "/category/stoles"], ["Shawls", "/category/shawls"], ["Ghutras", "/category/ghutras"], ["All pieces", "/shop"]]],
  ["Help", [["Track your order", "/track"], ["Contact us", "/contact"], ["FAQ", "/faq"], ["Product care", "/care"]]],
  ["Company", [["About us", "/about"], ["Craftsmanship and heritage", "/craftsmanship"]]],
  ["Policies", [["Shipping", "/shipping-policy"], ["Returns and refunds", "/returns-policy"], ["Privacy", "/privacy"], ["Terms", "/terms"]]],
];

export default async function ShopLayout({ children }: { children: React.ReactNode }) {
  const c = await getConfig();
  return (
    <>
      <a href="#main" className="sr-only focus:not-sr-only">Skip to content</a>
      <Header name={c.store_name} freeAbove={c.free_shipping_threshold} />
      <main id="main" className="min-h-[60vh]">{children}</main>
      <footer className="mt-20 bg-charcoal text-ivory">
        <div className="wrap grid gap-8 py-12 sm:grid-cols-2 lg:grid-cols-5">
          <div className="text-sm text-ivory/75">
            <p className="mb-3 font-serif text-2xl tracking-widest text-ivory">{c.store_name}</p>
            <p>{c.business_address}</p><p>{c.support_phone}</p><p>{c.support_email}</p>
            <p className="mt-3 flex gap-4">
              {c.instagram_url && <a className="link" href={c.instagram_url} target="_blank" rel="noreferrer">Instagram</a>}
              {c.facebook_url && <a className="link" href={c.facebook_url} target="_blank" rel="noreferrer">Facebook</a>}
            </p>
          </div>
          {COLS.map(([heading, links]) => (
            <nav key={heading} aria-label={heading}>
              <p className="eyebrow mb-3">{heading}</p>
              <ul className="space-y-2 text-sm text-ivory/80">{links.map(([l, h]) => <li key={h}><Link href={h} className="hover:text-gold">{l}</Link></li>)}</ul>
            </nav>
          ))}
        </div>
        <p className="border-t border-ivory/10 py-4 text-center text-xs text-ivory/60">© {new Date().getFullYear()} {c.store_name}</p>
      </footer>
    </>
  );
}
