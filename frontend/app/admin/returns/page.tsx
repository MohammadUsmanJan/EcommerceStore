"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Table } from "@/components/admin/resource";
import { useStore } from "@/components/store";
import { api } from "@/lib/api";
import { inr, title, when } from "@/lib/format";

type Data = { returns: { id: number; order: string; reason: string; status: string; created_at: string }[]; refunds: { id: number; order: string; amount: string; reason: string; status: string; created_at: string }[] };

export default function Returns() {
  const { toast } = useStore();
  const [d, setD] = useState<Data | null>(null);
  const load = useCallback(() => api<Data>("admin/returns").then(setD), []);
  useEffect(() => { load(); }, [load]);
  const post = async (path: string, body: unknown = {}) => { try { await api(`admin/returns/${path}`, { method: "POST", body }); await load(); } catch (e) { toast((e as Error).message); } };
  const order = (n: string) => <Link className="link" href={`/admin/orders/${n}`}>{n}</Link>;
  return (
    <>
      <h1>Returns and refunds</h1>
      <h3>Return requests</h3>
      <Table head={["Order", "Reason", "Status", "Requested", "Actions"]} rows={(d?.returns ?? []).map((r) => [order(r.order), r.reason, title(r.status), when(r.created_at),
        <span key="a" className="flex flex-wrap gap-2">
          {r.status === "requested" && <button className="link" onClick={() => post(`${r.id}/resolve`, { action: "approve" })}>Approve</button>}
          {r.status === "approved" && <><button className="link" onClick={() => post(`${r.id}/resolve`, { action: "receive" })}>Received, restock and refund</button><button className="link" onClick={() => post(`${r.id}/resolve`, { action: "receive", restock: false })}>Received damaged, refund only</button></>}
          {["requested", "approved"].includes(r.status) && <button className="link" onClick={() => { const note = prompt("Reason shown to the customer"); if (note !== null) post(`${r.id}/resolve`, { action: "reject", note }); }}>Reject</button>}
        </span>,
      ])} />
      <h3>Refunds</h3>
      <Table head={["Order", "Amount", "Reason", "Status", "Created", "Actions"]} rows={(d?.refunds ?? []).map((r) => [order(r.order), inr(r.amount), r.reason, title(r.status), when(r.created_at),
        r.status === "manual" ? <button key="p" className="link" onClick={() => confirm("Have you sent this money to the customer?") && post(`${r.id}/refund-paid`)}>Mark as paid</button> : "—",
      ])} />
    </>
  );
}
