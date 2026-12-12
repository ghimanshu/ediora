"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import styles from "./PricingCalculator.module.css";

type Line = { label: string; amount: number; billing: "annual" | "one-time" | "per-article" };
type Selection = { plan: string; lines: Line[]; articleRates: Line[] };
const money = (amount: number) => `₹${new Intl.NumberFormat("en-IN").format(amount)}`;
const linePrice = (line: Line) => `${money(line.amount)}${line.billing === "annual" ? "/year" : line.billing === "per-article" ? "/article" : " one-time"}`;

export default function PricingCheckout() {
  const [selection, setSelection] = useState<Selection | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [auth, setAuth] = useState<"checking" | "signed-out" | "editor" | "wrong-role">("checking");
  const [method, setMethod] = useState<"upi" | "bank">("upi");
  const [requestSent, setRequestSent] = useState(false);
  const [requestBusy, setRequestBusy] = useState(false);
  const [requestError, setRequestError] = useState("");
  const [editorEmail, setEditorEmail] = useState("");

  useEffect(() => {
    try {
      const saved = sessionStorage.getItem("journalsetu-pricing-selection");
      if (saved) {
        const parsed = JSON.parse(saved) as Selection;
        if (typeof parsed.plan === "string" && Array.isArray(parsed.lines) && parsed.lines.length > 0 && Array.isArray(parsed.articleRates) && [...parsed.lines, ...parsed.articleRates].every((line) => typeof line.label === "string" && typeof line.amount === "number" && Number.isFinite(line.amount) && line.amount >= 0 && ["annual", "one-time", "per-article"].includes(line.billing))) setSelection(parsed);
      }
    } catch { /* An unavailable or invalid selection can be recreated on the pricing page. */ }
    fetch("/api/auth/me", { credentials: "include", cache: "no-store" }).then(async (response) => {
      if (!response.ok) return setAuth("signed-out");
      const user = await response.json();
      setAuth(user?.role === "editor" ? "editor" : "wrong-role");
      if (user?.role === "editor" && typeof user.email === "string") setEditorEmail(user.email);
    }).catch(() => setAuth("signed-out")).finally(() => setLoaded(true));
  }, []);

  if (!loaded) return <div className={styles.checkoutPage}><p>Loading your selection…</p></div>;
  if (!selection) return <div className={styles.checkoutPage}><span className={styles.introEyebrow}>Your selection</span><h1>Start with a plan</h1><p>Choose a plan and any add-ons to review your bill.</p><Link href="/pricing" className={`${styles.planLink} ${styles.primaryLink}`}>View plans</Link></div>;
  const currentSelection = selection;
  const total = currentSelection.lines.reduce((sum, line) => sum + line.amount, 0);
  async function requestPaymentLink() {
    if (!editorEmail || requestBusy) return;
    setRequestBusy(true); setRequestError("");
    const details = currentSelection.lines.map((line) => `${line.label}: ${linePrice(line)}`).join("\n");
    const usage = currentSelection.articleRates.length ? `\nUsage-based charges:\n${currentSelection.articleRates.map((line) => `${line.label}: ${linePrice(line)}`).join("\n")}` : "";
    try {
      await api("contact", { name: `Editor checkout — ${currentSelection.plan}`, email: editorEmail, message: `New pricing checkout request\n\nPlan: ${currentSelection.plan}\nFirst-year total: ${money(total)}\nPayment method requested: ${method === "upi" ? "UPI" : "Bank Transfer"}\n\nSelected items:\n${details}${usage}\n\nPlease reply with the payment details. The editor will pay the amount, then reply with the transaction ID and payment screenshot for verification.\n\nAdmin process:\n1. Send the UPI or bank details.\n2. Wait for the editor's transaction reference and screenshot.\n3. Verify the payment.\n4. Approve the editor's JournalSetu portal access.` });
      setRequestSent(true);
    } catch (error) { setRequestError((error as Error).message); }
    finally { setRequestBusy(false); }
  }

  if (auth !== "editor") return <div className={`${styles.pricing} ${styles.checkoutPage}`}>
    <Link href="/pricing" className={styles.backLink}>← Back to plans</Link>
    <div className={styles.checkoutIntro}><span className={styles.introEyebrow}>Editor account required</span><h1>Sign in to continue</h1><p>Your plan and add-ons are saved temporarily in this browser. Sign in with an editor account to continue to payment.</p></div>
    <section className={styles.checkoutCard}><h2>{auth === "wrong-role" ? "Please use an editor account" : "Continue securely"}</h2><p className={styles.checkoutDescription}>After signing in, return to this checkout page and your saved selection will still be available.</p><div className={styles.checkoutAction}><Link href="/login?returnTo=/pricing/checkout" className={`${styles.planLink} ${styles.primaryLink}`}>Sign in as editor →</Link><Link href="/register/editor?returnTo=/pricing/checkout" className={`${styles.planLink} ${styles.secondaryLink}`}>Register as editor</Link></div></section>
  </div>;

  return <div className={`${styles.pricing} ${styles.checkoutPage}`}>
    <Link href="/pricing" className={styles.backLink}>← Back to plans</Link>
    <div className={styles.checkoutIntro}><span className={styles.introEyebrow}>Your journal, your next chapter</span><h1>Review your bill</h1><p>Check your selection and choose how you would like to pay.</p>{auth === "editor" && <p className={styles.pendingCheckoutNotice} role="status"><strong>Pending checkout</strong> — your saved plan and add-ons are ready to continue.</p>}</div>
    <div className={styles.checkoutGrid}>
      <section className={styles.checkoutCard} aria-labelledby="bill-heading">
        <span className={styles.introEyebrow}>Order summary</span><h2 id="bill-heading">{selection.plan}</h2><p className={styles.checkoutDescription}>First-year fixed charges</p>
        <ul className={styles.billLines}>{selection.lines.map((line, index) => <li key={`${line.label}-${index}`}><span>{line.label}</span><strong>{linePrice(line)}</strong></li>)}</ul>
        <div className={styles.estimateTotal}><span>First-year total <small>Includes applicable taxes</small></span><strong>{money(total)}</strong></div>
        {selection.articleRates.length > 0 && <div className={styles.usageBlock}><h3>Usage-based charges</h3><ul className={styles.billLines}>{selection.articleRates.map((line, index) => <li key={`${line.label}-${index}`}><span>{line.label}</span><strong>{linePrice(line)}</strong></li>)}</ul><p>These charges are separate from the total and depend on actual usage.</p></div>}
        <p className={styles.checkoutDescription}>Annual charges renew each year. One-time charges apply only once.</p>
      </section>
      <section className={styles.checkoutCard} aria-labelledby="payment-heading">
        <span className={styles.introEyebrow}>Payment method</span><h2 id="payment-heading">How would you like to pay?</h2><p className={styles.checkoutDescription}>Choose a method to see the next step.</p>
        <div className={styles.paymentChoices}>
          <label className={`${styles.paymentChoice} ${method === "upi" ? styles.paymentSelected : ""}`}><input type="radio" name="payment-method" checked={method === "upi"} onChange={() => setMethod("upi")} /><span><strong>UPI</strong><small>Pay using your preferred UPI app</small></span></label>
          <label className={`${styles.paymentChoice} ${method === "bank" ? styles.paymentSelected : ""}`}><input type="radio" name="payment-method" checked={method === "bank"} onChange={() => setMethod("bank")} /><span><strong>Bank transfer</strong><small>Pay directly from your bank account</small></span></label>
        </div>
        <div className={styles.paymentNotice}><strong>{method === "upi" ? "Request a UPI payment link" : "Request bank transfer details"}</strong><p>We will prepare the {method === "upi" ? "UPI payment link" : "bank transfer instructions"} for your selected plan.</p>{requestError && <p className="message error" role="alert">{requestError}</p>}{requestSent ? <p role="status"><strong>Request sent.</strong> The admin has received your plan details and will reply with payment instructions. After paying, reply with your transaction ID and screenshot.</p> : <button type="button" className={`${styles.planLink} ${styles.primaryLink}`} disabled={requestBusy} onClick={() => void requestPaymentLink()}>{requestBusy ? "Sending request…" : "Send request for Payment Link →"}</button>}</div>
      </section>
    </div>
  </div>;
}
