"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { inr, off } from "@/lib/format";
import type { Card } from "@/lib/types";
import { useStore } from "./store";

export function Price({ price, mrp, large }: { price: string; mrp: string | null; large?: boolean }) {
  const pct = off(price, mrp);
  return (
    <p className={large ? "text-2xl" : "text-sm"}>
      <span>{inr(price)}</span>
      {pct > 0 && <><s className="ml-2 text-muted">{inr(mrp!)}</s><span className="ml-2 text-earth">{pct}% off</span></>}
    </p>
  );
}

function QuickView({ p, close }: { p: Card; close: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const { addToCart } = useStore();
  const [id, setId] = useState((p.variants.find((v) => v.available > 0) ?? p.variants[0]).id);
  const v = p.variants.find((x) => x.id === id)!;
  useEffect(() => { ref.current?.showModal(); }, []);
  return (
    <dialog ref={ref} onClose={close} aria-label={p.name} className="m-auto w-[min(46rem,94vw)] bg-ivory p-0 backdrop:bg-charcoal/60">
      <div className="grid sm:grid-cols-2">
        {p.images[0] && <img src={p.images[0].url} alt={p.images[0].alt} className="aspect-[4/5] w-full object-cover" />}
        <div className="space-y-4 p-6">
          <button className="float-right text-sm" onClick={close}>Close</button>
          <h3>{p.name}</h3>
          <Price price={v.price} mrp={v.compare_at_price} />
          <label className="label">Colour
            <select className="input mt-1" value={id} onChange={(e) => setId(Number(e.target.value))}>
              {p.variants.map((x) => <option key={x.id} value={x.id}>{x.colour} {x.design}{x.available ? "" : " (sold out)"}</option>)}
            </select>
          </label>
          <button className="btn w-full" disabled={!v.available} onClick={async () => { if (await addToCart(id)) close(); }}>{v.available ? "Add to bag" : "Sold out"}</button>
          <Link className="link block text-sm" href={`/products/${p.slug}`}>View full details</Link>
        </div>
      </div>
    </dialog>
  );
}

export function ProductCard({ p }: { p: Card }) {
  const { wishlist, toggleWish } = useStore();
  const [quick, setQuick] = useState(false);
  const saved = wishlist.includes(p.id);
  return (
    <article className="group fade-up">
      <div className="relative overflow-hidden bg-beige">
        <Link href={`/products/${p.slug}`}>
          {p.images[0] && <img src={p.images[0].url} alt={p.images[0].alt || p.name} loading="lazy" className="aspect-[4/5] w-full object-cover transition-transform duration-700 group-hover:scale-105" />}
          {p.images[1] && <img src={p.images[1].url} alt="" loading="lazy" className="absolute inset-0 h-full w-full object-cover opacity-0 transition-opacity duration-500 group-hover:opacity-100" />}
        </Link>
        <button aria-label={saved ? "Remove from wishlist" : "Add to wishlist"} aria-pressed={saved} onClick={() => toggleWish(p.id)} className="absolute right-2 top-2 h-9 w-9 rounded-full bg-ivory/90 text-lg text-earth">{saved ? "♥" : "♡"}</button>
        {!p.in_stock && <span className="absolute left-2 top-2 bg-charcoal px-2 py-1 text-[10px] uppercase tracking-widest text-ivory">Sold out</span>}
        <button onClick={() => setQuick(true)} className="absolute inset-x-2 bottom-2 bg-ivory/95 py-2 text-xs uppercase tracking-widest transition-opacity focus:opacity-100 lg:opacity-0 lg:group-hover:opacity-100">Quick view</button>
      </div>
      <div className="pt-3">
        <h3 className="text-lg"><Link href={`/products/${p.slug}`}>{p.name}</Link></h3>
        <p className="text-xs text-muted">{p.material}{p.rating_count > 0 && ` · ★ ${Number(p.rating_avg).toFixed(1)} (${p.rating_count})`}</p>
        <Price price={p.price} mrp={p.compare_at_price} />
      </div>
      {quick && <QuickView p={p} close={() => setQuick(false)} />}
    </article>
  );
}

export function Grid({ items }: { items: Card[] }) {
  return <div className="grid grid-cols-2 gap-x-4 gap-y-10 lg:grid-cols-4">{items.map((p) => <ProductCard key={p.id} p={p} />)}</div>;
}
