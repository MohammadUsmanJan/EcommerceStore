"use client";

import Link from "next/link";
import Script from "next/script";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/api";
import { useStore } from "./store";

declare global { interface Window { google?: { accounts: { id: { initialize: (o: unknown) => void; renderButton: (el: HTMLElement, o: unknown) => void } } } } }

/** Only same-site paths, so a crafted link cannot send a signed-in shopper elsewhere. */
function nextPath() {
  const n = new URLSearchParams(location.search).get("next") ?? "";
  return /^\/(?![/\\])[\w\-/]*$/.test(n) ? n : "/account";
}

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const { refresh, googleClientId } = useStore();
  const router = useRouter();
  const [f, setF] = useState({ identifier: "", password: "", first_name: "", marketing_consent: false });
  const [code, setCode] = useState("");
  const [verifying, setVerifying] = useState(false);
  const [error, setError] = useState("");

  const done = async () => { await refresh(); router.push(nextPath()); };
  const run = async (fn: () => Promise<unknown>) => { setError(""); try { await fn(); } catch (e) { setError((e as Error).message); } };

  const google = () => {
    const el = document.getElementById("google-btn");
    if (!el || !window.google) return;
    window.google.accounts.id.initialize({ client_id: googleClientId, callback: (r: { credential: string }) => run(async () => { await api("auth/google", { body: { credential: r.credential } }); await done(); }) });
    window.google.accounts.id.renderButton(el, { theme: "outline", size: "large", width: 320 });
  };

  if (verifying) return (
    <form className="wrap max-w-md space-y-4 py-16" onSubmit={(e) => { e.preventDefault(); run(async () => { await api("auth/verify", { body: { code } }); await done(); }); }}>
      <h1>Verify your account</h1>
      <p className="text-sm">We sent a 6-digit code to {f.identifier}.</p>
      <input className="input" inputMode="numeric" maxLength={6} required aria-label="Verification code" value={code} onChange={(e) => setCode(e.target.value)} />
      {error && <p className="error">{error}</p>}
      <button className="btn w-full">Verify</button>
      <div className="flex justify-between text-sm">
        <button type="button" className="link" onClick={() => run(() => api("auth/resend", { method: "POST" }))}>Send a new code</button>
        <button type="button" className="link" onClick={done}>Do this later</button>
      </div>
    </form>
  );

  return (
    <form className="wrap max-w-md space-y-4 py-16" onSubmit={(e) => {
      e.preventDefault();
      run(async () => {
        if (mode === "login") { await api("auth/login", { body: { identifier: f.identifier, password: f.password } }); await done(); }
        else { await api("auth/register", { body: f }); await refresh(); setVerifying(true); }
      });
    }}>
      <h1>{mode === "login" ? "Sign in" : "Create account"}</h1>
      {mode === "register" && <label className="label">First name<input className="input mt-1" value={f.first_name} onChange={(e) => setF({ ...f, first_name: e.target.value })} autoComplete="given-name" /></label>}
      <label className="label">Email or mobile number<input className="input mt-1" required value={f.identifier} onChange={(e) => setF({ ...f, identifier: e.target.value })} autoComplete="username" /></label>
      <label className="label">Password<input type="password" className="input mt-1" required value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} autoComplete={mode === "login" ? "current-password" : "new-password"} /></label>
      {mode === "register" && <label className="flex gap-2 text-sm"><input type="checkbox" checked={f.marketing_consent} onChange={(e) => setF({ ...f, marketing_consent: e.target.checked })} />Send me news and offers</label>}
      {error && <p className="error" role="alert">{error}</p>}
      <button className="btn w-full">{mode === "login" ? "Sign in" : "Create account"}</button>
      {googleClientId && <><Script src="https://accounts.google.com/gsi/client" onReady={google} /><div id="google-btn" className="flex justify-center" /></>}
      <div className="flex justify-between text-sm">
        {mode === "login" ? <><Link className="link" href="/forgot-password">Forgot password?</Link><Link className="link" href="/register">Create an account</Link></> : <Link className="link" href="/login">Already have an account? Sign in</Link>}
      </div>
    </form>
  );
}
