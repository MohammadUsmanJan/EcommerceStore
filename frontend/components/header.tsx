"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { inr } from "@/lib/format";
import { useStore } from "./store";

const NAV = [["Stoles", "/category/stoles"], ["Shawls", "/category/shawls"], ["Ghutras", "/category/ghutras"], ["Shop all", "/shop"], ["Craftsmanship", "/craftsmanship"]];
type Hit = { name: string; slug: string; price: string; image: string | null };

function Search({ onDone }: { onDone: () => void }) {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<Hit[]>([]);
  const router = useRouter();
  useEffect(() => {
    if (q.trim().length < 2) return setHits([]);
    const t = setTimeout(() => api<Hit[]>(`products/autocomplete?q=${encodeURIComponent(q)}`).then(setHits).catch(() => setHits([])), 250);
    return () => clearTimeout(t);
  }, [q]);
  return (
    <form role="search" className="wrap relative py-3" onSubmit={(e) => { e.preventDefault(); onDone(); router.push(`/shop?q=${encodeURIComponent(q)}`); }}>
      <input autoFocus className="input" placeholder="Search stoles, shawls, ghutras…" aria-label="Search products" value={q} onChange={(e) => setQ(e.target.value)} />
      {hits.length > 0 && (
        <ul className="absolute inset-x-4 top-full z-40 border border-charcoal/10 bg-white shadow-xl">
          {hits.map((h) => (
            <li key={h.slug}>
              <Link href={`/products/${h.slug}`} onClick={onDone} className="flex items-center gap-3 p-2 hover:bg-beige">
                {h.image && <img src={h.image} alt="" className="h-12 w-10 object-cover" />}
                <span className="flex-1 text-sm">{h.name}</span><span className="text-sm text-muted">{inr(h.price)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </form>
  );
}

export function Header({ name, freeAbove }: { name: string; freeAbove: string }) {
  const { user, cart } = useStore();
  const [open, setOpen] = useState<"" | "menu" | "search">("");
  const path = usePathname();
  useEffect(() => setOpen(""), [path]);
  return (
    <header className="sticky top-0 z-30 border-b border-charcoal/10 bg-ivory/95 backdrop-blur">
      <p className="bg-charcoal py-1.5 text-center text-[11px] uppercase tracking-[0.2em] text-ivory">Free delivery in India above {inr(freeAbove)}</p>
      <div className="wrap flex h-16 items-center justify-between gap-4">
        <button className="text-sm lg:hidden" aria-expanded={open === "menu"} onClick={() => setOpen(open === "menu" ? "" : "menu")}>Menu</button>
        <Link href="/" className="font-serif text-3xl tracking-[0.12em]">{name}</Link>
        <nav className="hidden gap-7 lg:flex" aria-label="Main">
          {NAV.map(([label, href]) => <Link key={href} href={href} className={`text-xs uppercase tracking-[0.18em] hover:text-gold ${path === href ? "text-gold" : ""}`}>{label}</Link>)}
        </nav>
        <div className="flex items-center gap-4 text-sm">
          <button onClick={() => setOpen(open === "search" ? "" : "search")}>Search</button>
          <Link href={user ? "/account" : "/login"} className="hidden sm:inline">{user ? "Account" : "Sign in"}</Link>
          <Link href="/cart">Bag ({cart?.count ?? 0})</Link>
        </div>
      </div>
      {open === "search" && <Search onDone={() => setOpen("")} />}
      {open === "menu" && (
        <nav className="wrap flex flex-col gap-3 pb-4 lg:hidden" aria-label="Mobile">
          {[...NAV, [user ? "My account" : "Sign in", user ? "/account" : "/login"], ["Track your order", "/track"]].map(([label, href]) => <Link key={href} href={href}>{label}</Link>)}
        </nav>
      )}
    </header>
  );
}
