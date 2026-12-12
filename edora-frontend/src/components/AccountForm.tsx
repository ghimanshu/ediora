"use client";
import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import AuthCardHeader from "@/components/AuthCardHeader";
import { api } from "@/lib/api";
export default function AccountForm({ mode }: { mode: "login" | "register" | "resend" | "contact" }) {
  const [message, setMessage] = useState(""); const [error, setError] = useState(false); const [busy, setBusy] = useState(false);
  const [captcha, setCaptcha] = useState<{captcha_id: string; image: string} | null>(null);
  const [captchaAnswer, setCaptchaAnswer] = useState("");
  const [captchaLoading, setCaptchaLoading] = useState(false);
  const router = useRouter();
  async function refreshCaptcha() {
    setCaptchaLoading(true); setCaptcha(null); setCaptchaAnswer("");
    try { const challenge = await api("auth/register/captcha"); setCaptcha(challenge); }
    catch { setMessage("Could not load the verification code. Please try again."); setError(true); }
    finally { setCaptchaLoading(false); }
  }
  useEffect(() => { if (mode === "register") void refreshCaptcha(); }, [mode]);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); const form = e.currentTarget; const data = Object.fromEntries(new FormData(form));
    setBusy(true); setMessage(""); setError(false);
    try {
      if (mode === "register" && data.password !== data.confirmPassword) throw new Error("Passwords do not match");
      if (mode === "register") {
        if (!captcha || !captchaAnswer.trim()) throw new Error("Enter the verification code.");
        data.captcha_id = captcha.captcha_id; data.captcha_answer = captchaAnswer;
        try {
          const pending = sessionStorage.getItem("journalsetu-pricing-selection");
          if (pending) {
            const selection = JSON.parse(pending) as { plan?: string; lines?: Array<{ label: string }> };
            (data as Record<string, unknown>).pending_purchase = { plan: selection.plan ?? "Selected plan", addons: selection.lines?.slice(1).map(line => line.label).join(", ") || "No add-ons selected" };
          }
        } catch { /* Continue registration if saved checkout data is unavailable. */ }
      }
      delete data.confirmPassword;
      const path = mode === "contact" ? "contact" : `auth/${mode === "resend" ? "resend-verification" : mode}`;
      const result = await api(path, data);
      if (mode === "login") { const user = await api("auth/me"); const pendingCheckout = typeof window !== "undefined" && sessionStorage.getItem("journalsetu-pricing-selection"); router.push(pendingCheckout && user.role === "editor" ? "/pricing/checkout" : user.role === "super_admin" ? "/admin" : user.role === "reviewer" ? "/reviewer" : "/dashboard/journal"); router.refresh(); }
      else { setMessage(result.message); form.reset(); if (mode === "register") void refreshCaptcha(); }
    } catch (e) { setMessage((e as Error).message); setError(true); if (mode === "register" && data.captcha_id) void refreshCaptcha(); }
    finally { setBusy(false); }
  }
  const title = { login: "Welcome back", register: "Create your editor account", resend: "Verify your email", contact: "Let’s talk." }[mode];
  return <section className={mode === "contact" ? "form-panel" : `form-panel auth-panel auth-${mode}`}>{mode !== "contact" ? <AuthCardHeader /> : <span className="eyebrow">JournalSetu community</span>}<h1>{title}</h1><p>{mode === "register" ? "Create your editor account. We’ll send a verification link to your email." : mode === "contact" ? "Send a message to the JournalSetu team." : mode === "resend" ? "Enter your email to receive a new verification link." : "Sign in to your publishing workspace."}</p>
    <form onSubmit={submit}><div className="fields">
      {mode === "register" && <><label>First name<input name="first_name" autoComplete="given-name" maxLength={80} required /></label><label>Last name<input name="last_name" autoComplete="family-name" maxLength={80} required /></label><label>Phone<input name="phone" type="tel" autoComplete="tel" minLength={7} maxLength={25} required /></label><label>Gender<select name="gender" required defaultValue=""><option value="" disabled>Select an option</option>{["Male", "Female", "Other", "Prefer not to say"].map(g => <option key={g}>{g}</option>)}</select></label></>}
      {mode === "contact" && <label className="wide">Name<input name="name" autoComplete="name" maxLength={100} required /></label>}
      <label className="wide">Email address<input name="email" type="email" autoComplete="email" maxLength={254} required /></label>
      {(mode === "login" || mode === "register") && <label className={mode === "register" ? "" : "wide"}>Password<input name="password" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} minLength={mode === "register" ? 6 : 1} maxLength={128} pattern={mode === "register" ? "(?=.*[A-Za-z])(?=.*[0-9]).{6,128}" : undefined} title={mode === "register" ? "Use at least 6 characters, including a letter and a number." : undefined} required />{mode === "register" && <small>Use at least 6 characters, including a letter and a number.</small>}</label>}
      {mode === "register" && <label>Confirm password<input name="confirmPassword" type="password" autoComplete="new-password" minLength={6} maxLength={128} required /></label>}
      {mode === "register" && <div className="wide registration-captcha"><span className="registration-captcha-title">Verification code</span><div className="registration-captcha-row"><div className="registration-captcha-image">{captcha ? <img src={captcha.image} width={152} height={44} alt="Verification code" /> : <span role="status">{captchaLoading ? "Loading…" : "Code unavailable"}</span>}<button type="button" className="secondary registration-captcha-refresh" aria-label="Refresh verification code" title="Refresh verification code" disabled={captchaLoading || busy} onClick={() => void refreshCaptcha()}><svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M20 7v5h-5M4 17v-5h5"/><path d="M5.6 9a7 7 0 0 1 11.5-2L20 12M4 12l2.9 5a7 7 0 0 0 11.5-2"/></svg></button></div><label>Enter the code<input value={captchaAnswer} onChange={e => setCaptchaAnswer(e.target.value)} autoComplete="off" maxLength={12} required /></label></div></div>}
      {mode === "contact" && <label className="wide">Message<textarea name="message" minLength={10} maxLength={5000} required /></label>}
    </div><button disabled={busy || (mode === "register" && !captcha)} type="submit">{busy ? "Please wait…" : { login: "Log in", register: "Create editor account", resend: "Send verification email", contact: "Send message" }[mode]}</button></form>
    {message && <p role={error ? "alert" : "status"} className={`message ${error ? "error" : ""}`}>{message}</p>}
    {mode === "login" && <><p>New to JournalSetu? <Link className="textlink" href="/register/editor">Register as an editor</Link></p><Link className="textlink" href="/resend-verification">Resend verification email</Link></>}
    {(mode === "register" || mode === "resend") && <p><Link className="textlink" href="/login">Back to log in</Link> · <Link className="textlink" href="/resend-verification">Resend email</Link></p>}
  </section>;
}
