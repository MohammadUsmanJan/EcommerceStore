"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useStore } from "@/components/store";

const NAV = [["Dashboard", "/admin"], ["Orders", "/admin/orders"], ["Returns and refunds", "/admin/returns"], ["Products", "/admin/products"], ["Categories", "/admin/catalogue"], ["Inventory", "/admin/inventory"], ["Customers", "/admin/customers"], ["Support", "/admin/support"], ["Marketing", "/admin/marketing"], ["Settings", "/admin/settings"]];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const { user, ready } = useStore();
  const path = usePathname();
  if (!ready) return <p className="p-10">Loading…</p>;
  // This only hides the screens. Every admin API call is authorised on the server.
  if (!user || user.role === "customer") return <div className="p-10"><p>Staff sign-in required.</p><Link className="btn mt-3" href="/login?next=/admin">Sign in</Link></div>;
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[14rem_1fr]">
      <aside className="bg-charcoal p-4 text-ivory">
        <p className="mb-4 font-serif text-xl">Store admin</p>
        <nav aria-label="Admin" className="flex gap-3 overflow-x-auto lg:flex-col lg:gap-1">
          {NAV.map(([l, h]) => <Link key={h} href={h} className={`whitespace-nowrap px-2 py-1.5 text-sm ${(h === "/admin" ? path === h : path.startsWith(h)) ? "bg-ivory/15" : "hover:bg-ivory/10"}`}>{l}</Link>)}
          <Link href="/" className="whitespace-nowrap px-2 py-1.5 text-sm text-gold">View store</Link>
        </nav>
      </aside>
      <main className="min-w-0 space-y-6 p-4 lg:p-8">{children}</main>
    </div>
  );
}
