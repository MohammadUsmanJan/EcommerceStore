"use client";

import { useState } from "react";
import { api } from "@/lib/api";

export function Newsletter() {
  const [email, setEmail] = useState("");
  const [note, setNote] = useState("");
  return (
    <form className="mx-auto max-w-md" onSubmit={async (e) => {
      e.preventDefault();
      try { const r = await api<{ detail: string }>("newsletter", { body: { email } }); setNote(r.detail); setEmail(""); }
      catch (err) { setNote((err as Error).message); }
    }}>
      <div className="flex gap-2">
        <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Your email" aria-label="Email address" className="input" />
        <button className="btn">Subscribe</button>
      </div>
      <p className="mt-2 text-sm text-muted" role="status">{note}</p>
    </form>
  );
}
