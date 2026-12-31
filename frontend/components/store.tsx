"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Cart, User } from "@/lib/types";

type Store = {
  user: User | null; ready: boolean; googleClientId: string; cart: Cart | null; wishlist: number[];
  refresh: () => Promise<void>; setCart: (c: Cart) => void;
  addToCart: (variantId: number, quantity?: number) => Promise<boolean>;
  toggleWish: (productId: number) => Promise<void>; toast: (m: string) => void;
};

const Ctx = createContext<Store>(null as unknown as Store);
export const useStore = () => useContext(Ctx);

export function StoreProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const [googleClientId, setGoogle] = useState("");
  const [cart, setCart] = useState<Cart | null>(null);
  const [wishlist, setWishlist] = useState<number[]>([]);
  const [message, setMessage] = useState("");

  const toast = useCallback((m: string) => {
    setMessage(m);
    window.setTimeout(() => setMessage((cur) => (cur === m ? "" : cur)), 3500);
  }, []);

  const refresh = useCallback(async () => {
    try {
      const me = await api<{ user: User | null; google_client_id: string }>("auth/me");
      setUser(me.user);
      setGoogle(me.google_client_id);
      setCart(await api<Cart>("cart"));
      setWishlist(me.user ? (await api<{ id: number }[]>("wishlist")).map((p) => p.id) : []);
    } catch {
      toast("The shop service is not responding.");
    } finally {
      setReady(true);
    }
  }, [toast]);

  useEffect(() => { refresh(); }, [refresh]);

  const addToCart = async (variantId: number, quantity = 1) => {
    try {
      setCart(await api<Cart>("cart/items", { body: { variant_id: variantId, quantity } }));
      toast("Added to your bag");
      return true;
    } catch (e) {
      toast((e as Error).message);
      return false;
    }
  };

  const toggleWish = async (productId: number) => {
    if (!user) return toast("Sign in to save pieces to your wishlist.");
    const res = await api<{ saved: boolean }>("wishlist", { body: { product_id: productId } });
    setWishlist((w) => (res.saved ? [...w, productId] : w.filter((id) => id !== productId)));
    toast(res.saved ? "Saved to wishlist" : "Removed from wishlist");
  };

  return (
    <Ctx.Provider value={{ user, ready, googleClientId, cart, wishlist, refresh, setCart, addToCart, toggleWish, toast }}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-6 z-50 flex justify-center px-4">
        {message && <p className="fade-up bg-charcoal px-5 py-3 text-sm text-ivory shadow-lg">{message}</p>}
      </div>
    </Ctx.Provider>
  );
}
