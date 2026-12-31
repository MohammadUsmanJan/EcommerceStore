import Link from "next/link";
import { notFound } from "next/navigation";
import { inr } from "@/lib/format";
import { getConfig } from "@/lib/server";
import { pages } from "./content";

type Props = { params: Promise<{ info: string }> };

export async function generateMetadata({ params }: Props) {
  const slug = (await params).info;
  const page = pages[slug];
  return page ? { title: page.title, alternates: { canonical: `/${slug}` } } : {};
}

export default async function Info({ params }: Props) {
  const page = pages[(await params).info];
  if (!page) notFound();
  const c = await getConfig();
  const fill = (s: string) => s.replace(/\{(\w+)\}/g, (_, k) => ({ name: c.store_name, email: c.support_email, phone: c.support_phone, address: c.business_address, days: String(c.return_window_days), free: inr(c.free_shipping_threshold), codfee: inr(c.cod_fee) } as Record<string, string>)[k] ?? "");
  return (
    <article className="prose-page wrap max-w-3xl py-12">
      <h1 className="mb-6">{page.title}</h1>
      {page.draft && <p className="panel !border-gold text-sm">Draft text. Have it checked for your business before you take real orders.</p>}
      {page.sections.map(([heading, body], i) => (
        <section key={i}>
          {heading && <h2>{fill(heading)}</h2>}
          {body.map((p, n) => <p key={n}>{fill(p)}</p>)}
        </section>
      ))}
      <p><Link className="link" href="/contact">Contact us</Link></p>
    </article>
  );
}
