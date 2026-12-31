"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

const blank = { name: "", email: "", order_number: "", subject: "", message: "" };

export default function Contact() {
  const [f, setF] = useState(blank);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  useEffect(() => { const order = new URLSearchParams(location.search).get("order"); if (order) setF((v) => ({ ...v, order_number: order, subject: `Order ${order}` })); }, []);
  return (
    <form className="wrap max-w-xl space-y-3 py-14" onSubmit={async (e) => {
      e.preventDefault(); setError(""); setNote("");
      try { setNote((await api<{ detail: string }>("contact", { body: f })).detail); setF(blank); }
      catch (err) { setError((err as Error).message); }
    }}>
      <h1>Contact us</h1>
      <p className="text-muted">Questions about a piece or an order? Write to us. Our phone, email and address are at the foot of this page.</p>
      {(["name", "email", "order_number", "subject"] as const).map((k) => (
        <label key={k} className="label">{k.replace("_", " ")}<input className="input mt-1" type={k === "email" ? "email" : "text"} required={k !== "order_number"} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></label>
      ))}
      <label className="label">Message<textarea className="input mt-1" rows={5} required value={f.message} onChange={(e) => setF({ ...f, message: e.target.value })} /></label>
      {error && <p className="error">{error}</p>}
      {note && <p className="panel" role="status">{note}</p>}
      <button className="btn">Send message</button>
    </form>
  );
}
