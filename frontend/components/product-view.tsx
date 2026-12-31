"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/api";
import { day, inr } from "@/lib/format";
import type { Delivery, Product } from "@/lib/types";
import { Price } from "./product-card";
import { useStore } from "./store";

export function DeliveryCheck() {
  const [pin, setPin] = useState("");
  const [res, setRes] = useState<Delivery | null>(null);
  return (
    <form className="panel" onSubmit={async (e) => { e.preventDefault(); setRes(await api<Delivery>(`delivery?pincode=${encodeURIComponent(pin)}`)); }}>
      <label className="label" htmlFor="pin">Check delivery</label>
      <div className="flex gap-2">
        <input id="pin" className="input" inputMode="numeric" maxLength={6} placeholder="PIN code" value={pin} onChange={(e) => setPin(e.target.value)} required />
        <button className="btn-line">Check</button>
      </div>
      {res && (
        <p className="mt-2 text-sm" role="status">
          {res.serviceable ? <>Delivery between {day(res.eta_from!)} and {day(res.eta_to!)}. {res.cod_available ? "Cash on Delivery available." : "Prepaid only."} Delivery from {inr(res.charge)}, free on larger orders where eligible.</> : res.message}
        </p>
      )}
    </form>
  );
}

function Gallery({ images, name }: { images: Product["images"]; name: string }) {
  const [at, setAt] = useState(0);
  const [zoom, setZoom] = useState<{ x: number; y: number } | null>(null);
  const img = images[Math.min(at, images.length - 1)];
  if (!img) return <div className="aspect-[4/5] bg-beige" />;
  return (
    <div>
      <button type="button" aria-label="Zoom image" aria-pressed={!!zoom} className="block w-full overflow-hidden bg-beige"
        style={{ cursor: zoom ? "zoom-out" : "zoom-in" }}
        onClick={() => setZoom(zoom ? null : { x: 50, y: 50 })}
        onMouseMove={(e) => { if (!zoom) return; const r = e.currentTarget.getBoundingClientRect(); setZoom({ x: ((e.clientX - r.left) / r.width) * 100, y: ((e.clientY - r.top) / r.height) * 100 }); }}>
        <img src={img.url} alt={img.alt || name} fetchPriority="high" className="aspect-[4/5] w-full object-cover transition-transform duration-200"
          style={zoom ? { transform: "scale(2.2)", transformOrigin: `${zoom.x}% ${zoom.y}%` } : undefined} />
      </button>
      {images.length > 1 && (
        <div className="mt-2 flex gap-2 overflow-x-auto">
          {images.map((i, n) => (
            <button key={i.id} onClick={() => { setAt(n); setZoom(null); }} aria-label={`View image ${n + 1}`} className={`shrink-0 border-2 ${n === at ? "border-gold" : "border-transparent"}`}>
              <img src={i.url} alt="" className="h-20 w-16 object-cover" />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export function ProductView({ p, returnDays }: { p: Product; returnDays: number }) {
  const { addToCart, toggleWish, wishlist, user, toast } = useStore();
  const router = useRouter();
  const [id, setId] = useState((p.variants.find((v) => v.available > 0) ?? p.variants[0]).id);
  const [qty, setQty] = useState(1);
  const [email, setEmail] = useState("");
  const v = p.variants.find((x) => x.id === id)!;
  const forColour = p.images.filter((i) => i.colour === v.colour);
  const images = forColour.length ? forColour : p.images;
  const info: [string, string][] = [
    ["Description", p.description],
    ["Fabric and measurements", [`Material: ${p.material}`, `Pattern: ${p.pattern}`, `Size: ${p.dimensions}`, `Weight: ${p.weight_grams} g`, `SKU: ${v.sku}`].join("\n")],
    ["Craftsmanship and origin", [p.craftsmanship, p.origin && `Origin: ${p.origin}`].filter(Boolean).join("\n")],
    ["Washing and care", p.care],
    ["Shipping and returns", `Orders are dispatched from India with tracking. Unused pieces with tags can be returned within ${returnDays} days of delivery.`],
  ];
  return (
    <div className="grid gap-10 lg:grid-cols-2">
      <Gallery key={v.colour} images={images} name={p.name} />
      <div className="space-y-5">
        <p className="eyebrow"><Link href={`/category/${p.category}`}>{p.category_name}</Link></p>
        <h1>{p.name}</h1>
        {p.rating_count > 0 && <a href="#reviews" className="text-sm">★ {Number(p.rating_avg).toFixed(1)} · {p.rating_count} reviews</a>}
        <Price price={v.price} mrp={v.compare_at_price} large />
        <p className="text-xs text-muted">Inclusive of GST</p>
        <fieldset>
          <legend className="label">Colour: {v.colour}{v.design && ` · ${v.design}`}</legend>
          <div className="flex flex-wrap gap-2">
            {p.variants.map((x) => (
              <button key={x.id} title={`${x.colour} ${x.design}`} aria-label={`${x.colour} ${x.design}${x.available ? "" : " (sold out)"}`} aria-pressed={x.id === id} onClick={() => { setId(x.id); setQty(1); }}
                className={`h-10 w-10 rounded-full border-2 ${x.id === id ? "border-gold ring-2 ring-gold/40" : "border-charcoal/20"} ${x.available ? "" : "opacity-40"}`} style={{ background: x.colour_hex }} />
            ))}
          </div>
        </fieldset>
        <p className="text-sm" role="status">{v.available === 0 ? <span className="text-red-800">Out of stock</span> : v.available < 5 ? <span className="text-earth">Only {v.available} left</span> : "In stock"}</p>
        {v.available > 0 ? (
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-2 text-sm">Qty
              <select className="input !w-20" value={qty} onChange={(e) => setQty(Number(e.target.value))}>
                {Array.from({ length: v.available }, (_, i) => <option key={i + 1}>{i + 1}</option>)}
              </select>
            </label>
            <button className="btn flex-1" onClick={() => addToCart(id, qty)}>Add to bag</button>
            <button className="btn-line flex-1" onClick={async () => { if (await addToCart(id, qty)) router.push("/checkout"); }}>Buy now</button>
          </div>
        ) : (
          <form className="flex gap-2" onSubmit={async (e) => {
            e.preventDefault();
            try { toast((await api<{ detail: string }>("stock-alerts", { body: { variant_id: id, email } })).detail); }
            catch (err) { toast((err as Error).message); }
          }}>
            <input type="email" required className="input" placeholder="Email me when it is back" aria-label="Email for stock alert" value={email || user?.email || ""} onChange={(e) => setEmail(e.target.value)} />
            <button className="btn">Notify me</button>
          </form>
        )}
        <button className="link text-sm" onClick={() => toggleWish(p.id)}>{wishlist.includes(p.id) ? "♥ In your wishlist" : "♡ Add to wishlist"}</button>
        <DeliveryCheck />
        <div>
          {info.map(([h, body], i) => body && (
            <details key={h} open={i === 0} className="border-b border-charcoal/10 py-3">
              <summary className="cursor-pointer font-serif text-lg">{h}</summary>
              <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-charcoal/80">{body}</p>
            </details>
          ))}
        </div>
      </div>
    </div>
  );
}

export function Reviews({ p }: { p: Product }) {
  const { user, toast } = useStore();
  const [form, setForm] = useState({ rating: 5, title: "", body: "" });
  return (
    <section id="reviews" className="mt-16">
      <h2 className="mb-4">Ratings and reviews</h2>
      <div className="grid gap-8 lg:grid-cols-2">
        <div className="space-y-4">
          {p.reviews.length === 0 && <p className="text-muted">No reviews yet.</p>}
          {p.reviews.map((r) => (
            <article key={r.id} className="panel">
              <p className="text-gold" aria-label={`${r.rating} out of 5`}>{"★".repeat(r.rating)}{"☆".repeat(5 - r.rating)}</p>
              <h3>{r.title}</h3><p className="text-sm">{r.body}</p>
              <p className="mt-2 text-xs text-muted">{r.author} · {day(r.created_at)}{r.verified_purchase && " · Verified purchase"}</p>
            </article>
          ))}
        </div>
        {user ? (
          <form className="panel h-fit space-y-3" onSubmit={async (e) => {
            e.preventDefault();
            try { toast((await api<{ detail: string }>(`products/${p.slug}/reviews`, { body: form })).detail); setForm({ rating: 5, title: "", body: "" }); }
            catch (err) { toast((err as Error).message); }
          }}>
            <h3>Write a review</h3>
            <label className="label">Rating<select className="input" value={form.rating} onChange={(e) => setForm({ ...form, rating: Number(e.target.value) })}>{[5, 4, 3, 2, 1].map((n) => <option key={n}>{n}</option>)}</select></label>
            <input className="input" placeholder="Title" aria-label="Review title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
            <textarea className="input" rows={4} placeholder="Your experience" aria-label="Review" value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} />
            <button className="btn">Submit review</button>
          </form>
        ) : <p><Link className="link" href="/login">Sign in</Link> to write a review.</p>}
      </div>
    </section>
  );
}
