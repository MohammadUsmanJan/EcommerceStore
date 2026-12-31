import { notFound } from "next/navigation";
import { cache } from "react";
import type { Config } from "./types";

const API = process.env.API_INTERNAL_URL || "http://localhost:8000";

export async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${API}/api/${path}`, { cache: "no-store", headers: { "X-Forwarded-Proto": "https" } });
  if (res.status === 404) notFound();
  if (!res.ok) throw new Error(`API ${res.status} for ${path}`);
  return res.json();
}

export const getConfig = cache(() => get<Config>("config"));
