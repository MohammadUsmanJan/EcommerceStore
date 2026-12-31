"use client";

import { Resource } from "@/components/admin/resource";

export default function Support() {
  return (
    <>
      <h1>Support requests</h1>
      <p className="text-sm text-muted">Edit a request to reply. Saving a new reply emails it to the customer.</p>
      <Resource heading="Requests" path="tickets" canCreate={false} canDelete={false} columns={["name", "email", "order_number", "subject", "message", "status"]}
        fields={[{ name: "reply", type: "textarea" }, { name: "status", type: "select", required: true, options: [{ value: "open", label: "Open" }, { value: "closed", label: "Closed" }] }]} />
    </>
  );
}
