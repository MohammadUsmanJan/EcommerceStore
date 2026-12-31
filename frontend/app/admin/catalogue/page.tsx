"use client";

import { Resource, type Field } from "@/components/admin/resource";

const base: Field[] = [{ name: "name", required: true }, { name: "description", type: "textarea" }, { name: "image", type: "file" }];

export default function Catalogue() {
  return (
    <>
      <h1>Categories and collections</h1>
      <Resource heading="Categories" path="categories" columns={["name", "slug", "position"]} fields={[...base, { name: "position", type: "number" }]} defaults={{ position: 0 }} />
      <Resource heading="Collections" path="collections" columns={["name", "slug", "is_featured", "is_seasonal", "is_active"]} defaults={{ is_active: true }}
        fields={[...base, { name: "is_featured", type: "checkbox" }, { name: "is_seasonal", type: "checkbox" }, { name: "is_active", type: "checkbox" }]} />
    </>
  );
}
