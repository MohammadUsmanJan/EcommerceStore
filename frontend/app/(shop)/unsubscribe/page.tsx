"use client";

import { useState } from "react";
import { api } from "@/lib/api";

export default function Unsubscribe() {
  const [note, setNote] = useState("");
  return (
    <div className="wrap py-20 text-center">
      <h1>Newsletter</h1>
      {note ? <p className="mt-4">{note}</p> : <button className="btn mt-6" onClick={async () => setNote((await api<{ detail: string }>("newsletter/unsubscribe", { body: { token: new URLSearchParams(location.search).get("token") ?? "" } })).detail)}>Unsubscribe me</button>}
    </div>
  );
}
