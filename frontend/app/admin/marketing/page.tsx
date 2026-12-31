"use client";

import { useEffect, useState } from "react";
import { Resource, all, type Field } from "@/components/admin/resource";
import type { Category } from "@/lib/types";

const choice = (...v: string[]) => v.map((x) => ({ value: x, label: x }));

export default function Marketing() {
  const [cats, setCats] = useState<Category[]>([]);
  const [cols, setCols] = useState<Category[]>([]);
  useEffect(() => { all<Category>("categories").then(setCats); all<Category>("collections").then(setCols); }, []);
  const opts = (l: Category[]) => l.map((c) => ({ value: c.id, label: c.name }));
  const coupon: Field[] = [
    { name: "code", required: true }, { name: "description" }, { name: "kind", type: "select", required: true, options: choice("percent", "fixed") }, { name: "value", type: "number", required: true },
    { name: "min_subtotal", label: "Minimum order", type: "number" }, { name: "max_discount", type: "number" }, { name: "starts_at", type: "datetime" }, { name: "expires_at", type: "datetime" },
    { name: "usage_limit", label: "Total uses allowed", type: "number" }, { name: "per_customer_limit", label: "Uses per customer", type: "number" }, { name: "is_active", type: "checkbox" },
  ];
  return (
    <>
      <h1>Marketing</h1>
      <Resource heading="Coupons" path="coupons" columns={["code", "kind", "value", "used_count", "usage_limit", "expires_at", "is_active"]} fields={coupon} defaults={{ is_active: true, min_subtotal: 0, per_customer_limit: 1 }} />
      <Resource heading="Seasonal sales" path="sales" columns={["name", "percent", "starts_at", "ends_at", "is_active", "applied"]} defaults={{ is_active: true }}
        fields={[{ name: "name", required: true }, { name: "percent", label: "Percent off", type: "number", required: true }, { name: "category", label: "Category (blank for all)", type: "select", options: opts(cats) }, { name: "collection", label: "Collection (optional)", type: "select", options: opts(cols) }, { name: "starts_at", type: "datetime", required: true }, { name: "ends_at", type: "datetime", required: true }, { name: "is_active", type: "checkbox" }]} />
      <Resource heading="Homepage banners" path="banners" columns={["placement", "title", "link", "position", "is_active"]} defaults={{ is_active: true, position: 0, link: "/shop" }}
        fields={[{ name: "placement", type: "select", required: true, options: choice("hero", "promo") }, { name: "title", required: true }, { name: "subtitle" }, { name: "cta_text", label: "Button text" }, { name: "link" }, { name: "image", type: "file" }, { name: "position", type: "number" }, { name: "starts_at", type: "datetime" }, { name: "ends_at", type: "datetime" }, { name: "is_active", type: "checkbox" }]} />
      <Resource heading="Reviews" path="reviews" canCreate={false} columns={["product_name", "rating", "title", "body", "verified_purchase", "status"]} fields={[{ name: "status", type: "select", required: true, options: choice("pending", "approved", "rejected") }]} />
      <Resource heading="Testimonials" path="testimonials" columns={["name", "location", "quote", "is_active"]} defaults={{ is_active: true }} fields={[{ name: "name", required: true }, { name: "location" }, { name: "quote", type: "textarea", required: true }, { name: "is_active", type: "checkbox" }]} />
      <Resource heading="Newsletter subscribers" path="subscribers" canCreate={false} columns={["email", "is_active", "created_at"]} fields={[{ name: "is_active", type: "checkbox" }]} />
    </>
  );
}
