"use client";

import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/api";

export default function Forgot() {
  const [identifier, setIdentifier] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [step, setStep] = useState(1);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  return (
    <form className="wrap max-w-md space-y-4 py-16" onSubmit={async (e) => {
      e.preventDefault(); setError("");
      try {
        if (step === 1) { setNote((await api<{ detail: string }>("auth/password/forgot", { body: { identifier } })).detail); setStep(2); }
        else { setNote((await api<{ detail: string }>("auth/password/reset", { body: { identifier, code, password } })).detail); setStep(3); }
      } catch (err) { setError((err as Error).message); }
    }}>
      <h1>Reset password</h1>
      {note && <p className="panel text-sm" role="status">{note}</p>}
      {step === 1 && <label className="label">Email or mobile number<input className="input mt-1" required value={identifier} onChange={(e) => setIdentifier(e.target.value)} /></label>}
      {step === 2 && <>
        <label className="label">Code<input className="input mt-1" required inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} /></label>
        <label className="label">New password<input type="password" className="input mt-1" required value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" /></label>
      </>}
      {error && <p className="error">{error}</p>}
      {step < 3 ? <button className="btn w-full">{step === 1 ? "Send code" : "Set new password"}</button> : <Link className="btn w-full" href="/login">Sign in</Link>}
    </form>
  );
}
