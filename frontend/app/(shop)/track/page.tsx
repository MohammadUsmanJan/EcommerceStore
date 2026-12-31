"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/api";

export default function Track() {
  const router = useRouter();
  const [number, setNumber] = useState("");
  const [contact, setContact] = useState("");
  const [error, setError] = useState("");
  return (
    <form className="wrap max-w-md space-y-4 py-16" onSubmit={async (e) => {
      e.preventDefault(); setError("");
      try { const r = await api<{ number: string; token: string }>("orders/track", { body: { number, contact } }); router.push(`/order/${r.number}?token=${r.token}`); }
      catch (err) { setError((err as Error).message); }
    }}>
      <h1>Track your order</h1>
      <label className="label">Order number<input className="input mt-1" required value={number} onChange={(e) => setNumber(e.target.value)} placeholder="SJ…" /></label>
      <label className="label">Email or mobile used on the order<input className="input mt-1" required value={contact} onChange={(e) => setContact(e.target.value)} /></label>
      {error && <p className="error">{error}</p>}
      <button className="btn w-full">Track</button>
    </form>
  );
}
