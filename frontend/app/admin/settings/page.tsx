"use client";

import { useEffect, useState } from "react";
import { Form, Resource, type Field } from "@/components/admin/resource";
import { useStore } from "@/components/store";
import { api } from "@/lib/api";

const text = (...n: string[]): Field[] => n.map((name) => ({ name }));
const num = (...n: string[]): Field[] => n.map((name) => ({ name, type: "number", required: true }));
const FIELDS: Field[] = [
  ...text("store_name", "support_email", "support_phone", "gstin", "instagram_url", "facebook_url"), { name: "business_address", type: "textarea" },
  ...num("free_shipping_threshold", "cod_fee", "cod_max_order", "gst_threshold", "gst_rate_low", "gst_rate_high", "reservation_minutes", "return_window_days"),
  { name: "cod_enabled", label: "Cash on Delivery on", type: "checkbox" }, { name: "international_enabled", label: "International shipping on", type: "checkbox" },
];

export default function Settings() {
  const { user, toast } = useStore();
  const [s, setS] = useState<Record<string, unknown> | null>(null);
  useEffect(() => { api<Record<string, unknown>>("admin/settings").then(setS); }, []);
  if (!s) return <p>Loading…</p>;
  return (
    <>
      <h1>Settings</h1>
      {user?.role !== "admin" && <p className="panel">Only an admin can change these.</p>}
      <Form fields={FIELDS} initial={s} onSave={async (body) => { setS(await api("admin/settings", { method: "PATCH", body })); toast("Saved"); }} />
      <Resource heading="Delivery zones" path="zones" columns={["name", "country", "pincode_prefix", "charge", "serviceable", "cod_available", "min_days", "max_days"]}
        defaults={{ country: "IN", serviceable: true, cod_available: true, free_shipping_eligible: true, charge_per_extra_500g: 0, min_days: 3, max_days: 7 }}
        fields={[{ name: "name", required: true }, { name: "country", required: true }, { name: "pincode_prefix", label: "PIN prefix (blank = default)" }, ...num("charge", "charge_per_extra_500g", "min_days", "max_days"), { name: "serviceable", type: "checkbox" }, { name: "cod_available", type: "checkbox" }, { name: "free_shipping_eligible", type: "checkbox" }]} />
      {user?.role === "admin" && <Resource heading="Audit log" path="audit" canCreate={false} canDelete={false} columns={["created_at", "actor", "action", "object_type", "object_id"]} fields={[]} />}
    </>
  );
}
