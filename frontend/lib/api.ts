"use client";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

function csrf() {
  return document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] ?? "";
}

function readable(data: unknown): string {
  if (!data) return "";
  if (typeof data === "string") return data;
  if (Array.isArray(data)) return data.map(readable).join(" ");
  const o = data as Record<string, unknown>;
  if (o.detail) return readable(o.detail);
  if (o.errors) return (o.errors as string[]).join("\n");
  return Object.entries(o).map(([k, v]) => (k === "non_field_errors" ? readable(v) : `${k.replace(/_/g, " ")}: ${readable(v)}`)).join(" ");
}

export async function api<T = unknown>(path: string, init: { method?: string; body?: unknown; headers?: Record<string, string> } = {}): Promise<T> {
  const method = init.method ?? (init.body ? "POST" : "GET");
  const form = init.body instanceof FormData;
  if (method !== "GET" && !csrf()) await fetch("/api/auth/me");
  const res = await fetch(`/api/${path}`, {
    method,
    headers: { ...(init.body && !form ? { "Content-Type": "application/json" } : {}), ...(method !== "GET" ? { "X-CSRFToken": csrf() } : {}), ...init.headers },
    body: init.body ? (form ? (init.body as FormData) : JSON.stringify(init.body)) : undefined,
  });
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, res.status === 429 ? "Too many attempts. Please wait a minute." : readable(data) || "Something went wrong.");
  return data as T;
}
