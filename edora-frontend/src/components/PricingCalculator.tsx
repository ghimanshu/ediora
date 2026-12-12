"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import styles from "./PricingCalculator.module.css";

type PlanId = "basic" | "standard" | "premium";
type View = "details" | "addons";
type Popup = { planId: PlanId; view: View } | null;
type Feature = { name: string; description: string };
type Billing = "annual" | "one-time" | "crossref";
type Addon = Feature & {
  id: string;
  amount: number;
  priceLabel: string;
  billing: Billing;
  setupAmount?: number;
};
type LogoChoice = "none" | "three" | "five";
type IndexingChoice = "none" | "google" | "doaj" | "both";
type PdfChoice = "none" | "per-article" | "annual";
type PriceLine = {
  label: string;
  amount: number;
  billing: "annual" | "one-time" | "per-article";
};
type PriceBreakdown = {
  firstYearLines: PriceLine[];
  articleRates: PriceLine[];
  firstYearFixed: number;
};

type Plan = {
  id: PlanId;
  name: string;
  fixedFirstYear: number;
  highlights: string[];
};

const plans: Plan[] = [
  {
    id: "basic",
    name: "Basic Plan",
    fixedFirstYear: 9999,
    highlights: ["One journal setup assistance", "15 standard page templates", "Mobile-friendly website", "JournalSetu subdomain", "Zenodo integration and a Zenodo DOI"],
  },
  {
    id: "standard",
    name: "Standard Plan",
    fixedFirstYear: 24999,
    highlights: ["Everything in Basic Plan", "1 domain registration and setup", "Hosting with SSL","Crossref integration & DOI"," Manuscript-to-PDF creation","Author Matrix", "ISSN assistance and logo design"],
  },
  {
    id: "premium",
    name: "Premium Plan",
    fixedFirstYear: 44999,
    highlights: ["Everything in Standard Plan", "New Email setup", "Indexing assistance", "ORCID linkage","Email alerts", "User Statistics","Special Issues","Support & Maintenance"],
  },
];

const basicFeatures: Feature[] = [
  { name: "Setup assistance for one journal", description: "Help configuring one journal website and its initial settings." },
  { name: "15 standard page templates", description: "Ready-made layouts for common journal pages that can be filled with your journal's information." },
  { name: "Mobile-friendly website", description: "The journal website adjusts to fit phones, tablets, and computers." },
  { name: "JournalSetu subdomain", description: "A website address under JournalSetu's domain, so you do not need to purchase a separate domain for the Basic Plan." },
  { name: "Editor section", description: "A dedicated sign-in area where the journal's editorial team can access journal tools." },
  { name: "Manage Journal", description: "Tools to update journal details and manage its website content." },
  { name: "Zenodo integration and a Zenodo DOI for each article", description: "Zenodo is an online research repository. Each article receives a DOI (Digital Object Identifier), a permanent reference that helps readers find and cite it. ₹49 per article extra." },
];

const standardFeatures: Feature[] = [
  { name: "New domain registration and setup", description: "Register and configure a custom website address for your journal, such as yourjournal.org." },
  { name: "Hosting with SSL", description: "Keep the website available online. SSL encrypts the connection between the website and its visitors' browsers, helping protect information sent between them." },
  { name: "Crossref integration", description: "Connect the journal with Crossref, a DOI registration service, to register article details and Crossref DOIs. ₹149 per article extra." },
  { name: "Manuscript-to-PDF creation", description: "Convert an article manuscript into a PDF file that readers can open or download." },
  { name: "Author Matrix", description: "An organized listing of journal authors and their related details." },
  { name: "ISSN assistance", description: "Guidance with preparing and submitting an ISSN (International Standard Serial Number) application. ISSN approval is decided by the issuing authority." },
  { name: "Logo design", description: "Create a journal logo. The plan estimate includes the three-logo option." },
];

const premiumFeatures: Feature[] = [
  { name: "New email setup", description: "Set up one official email address for journal correspondence. Additional addresses are charged separately." },
  { name: "Indexing", description: "Assistance preparing the journal for Google Scholar or DOAJ (Directory of Open Access Journals). Each service decides whether to include a journal, so acceptance is not guaranteed." },
  { name: "ORCID linkage", description: "Connect article author information with ORCID (Open Researcher and Contributor ID), a service that gives researchers a persistent personal identifier." },
  { name: "Email alerts", description: "Send email notifications about article submissions and other journal updates." },
  { name: "User statistics", description: "View a summary of website activity, such as visitor trends." },
  { name: "Special Issue features", description: "Create and present a dedicated issue around a particular topic or theme." },
  { name: "Support and maintenance", description: "Receive ongoing help and maintenance for the journal website." },
  { name: "Payment Gateway Integration", description: "Connect an online payment service so the journal can collect payments through its website. Payment-provider transaction charges are separate." },
];

const addonsByPlan: Record<PlanId, Addon[]> = {
  basic: [
    { id: "domain", name: "New domain registration and setup", description: "Register and configure a custom website address for the journal.", amount: 1499, priceLabel: "₹1,499/year", billing: "annual" },
    { id: "hosting", name: "Hosting with SSL", description: "Keep the website online and encrypt visitors' connections to it.", amount: 2999, priceLabel: "₹2,999/year", billing: "annual" },
    { id: "logo-design", name: "Logo-Designing", description: "Professional logo concepts for your journal.", amount: 599, priceLabel: "₹599 one-time", billing: "one-time" },
    { id: "email-setup", name: "New email setup", description: "Set up one official email address for journal correspondence.", amount: 1599, priceLabel: "₹1,599/year", billing: "annual" },
    { id: "manu-to-pdf", name: "Manuscript to PDF", description: "Convert manuscripts to PDF format for your journal.", amount: 2499, priceLabel: "₹2,499/year", billing: "annual" },
    { id: "indexing-google", name: "Google Scholar Indexing", description: "Google Scholar indexing for your journal.", amount: 4999, priceLabel: "₹4,999 one-time", billing: "one-time" },
    { id: "indexing-doaj", name: "DOAJ Indexing", description: "DOAJ indexing for your journal.", amount: 5999, priceLabel: "₹5,999 one-time", billing: "one-time" },
    { id: "crossref", name: "Crossref integration and DOI", description: "Connect the journal to Crossref and register a permanent article identifier (DOI) for each article.", amount: 0, setupAmount: 5999, priceLabel: "₹5,999/year", billing: "crossref" },
    { id: "author-matrix", name: "Author Matrix", description: "Organize and display journal author details in one place.", amount: 2499, priceLabel: "₹2,499/year", billing: "annual" },
    { id: "issn", name: "ISSN assistance", description: "Help prepare and submit an ISSN application. Approval is decided by the issuing authority.", amount: 4999, priceLabel: "₹4,999 one-time", billing: "one-time" },
    { id: "orcid", name: "ORCID linkage", description: "Connect author information with researchers' ORCID identifiers.", amount: 2499, priceLabel: "₹2,499/year", billing: "annual" },
    { id: "email-alerts", name: "Email alerts", description: "Send email notifications for submissions and other journal updates.", amount: 2999, priceLabel: "₹2,999/year", billing: "annual" },
    { id: "statistics", name: "User statistics", description: "View a summary of website activity and visitor trends.", amount: 999, priceLabel: "₹999/year", billing: "annual" },
    { id: "special-issue", name: "Special Issue features", description: "Create and present a journal issue focused on a particular topic.", amount: 2499, priceLabel: "₹2,499/year", billing: "annual" },
    { id: "support", name: "Support and maintenance", description: "Ongoing help and maintenance for the journal website.", amount: 5999, priceLabel: "₹5,999/year", billing: "annual" },
    { id: "payment", name: "Payment Gateway Integration", description: "Connect an online payment service to collect payments on the website. Provider transaction fees are separate.", amount: 4999, priceLabel: "₹4,999 one-time (assumed)", billing: "one-time" },
  ],
  standard: [
    { id: "orcid", name: "ORCID linkage", description: "Connect author information with researchers' ORCID identifiers.", amount: 2499, priceLabel: "₹2,499/year", billing: "annual" },
    { id: "email-alerts", name: "Email alerts", description: "Send email notifications for submissions and other journal updates.", amount: 2999, priceLabel: "₹2,999/year", billing: "annual" },
    { id: "statistics", name: "User statistics", description: "View a summary of website activity and visitor trends.", amount: 999, priceLabel: "₹999/year", billing: "annual" },
    { id: "special-issue", name: "Special Issue features", description: "Create and present a journal issue focused on a particular topic.", amount: 2499, priceLabel: "₹2,499/year", billing: "annual" },
    { id: "support", name: "Support and maintenance", description: "Ongoing help and maintenance for the journal website.", amount: 5999, priceLabel: "₹5,999/year", billing: "annual" },
    { id: "payment", name: "Payment Gateway Integration", description: "Connect an online payment service to collect payments on the website. Provider transaction fees are separate.", amount: 4999, priceLabel: "₹4,999 one-time (assumed)", billing: "one-time" },
  ],
  premium: [
    { id: "payment", name: "Payment Gateway Integration", description: "Connect an online payment service to collect payments on the website. Provider transaction fees are separate.", amount: 4999, priceLabel: "₹4,999 one-time (assumed)", billing: "one-time" },
  ],
};

function formatPrice(value: number) {
  return `₹${new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(Math.round(value))}`;
}

function addonPriceDescription(addon: Addon) {
  if (addon.billing === "crossref") return `${formatPrice(addon.setupAmount ?? 0)} one-time setup + ${formatPrice(addon.amount)} per article`;
  return addon.priceLabel;
}

function FeatureTable({ features, label }: { features: Feature[]; label: string }) {
  return (
    <div className={styles.tableWrap}>
      <table className={styles.detailTable} aria-label={label}>
        <thead><tr><th scope="col">Feature</th><th scope="col">What it includes</th></tr></thead>
        <tbody>{features.map((feature) => <tr key={feature.name}><th scope="row">{feature.name}</th><td>{feature.description}</td></tr>)}</tbody>
      </table>
    </div>
  );
}

function PlanDetails({ planId }: { planId: PlanId }) {
  return (
    <div className={styles.featureDetails}>
      {planId !== "basic" && <><h3 className={styles.dialogSubheading}>Included from the Basic Plan</h3><FeatureTable features={basicFeatures} label="Basic Plan features included" /></>}
      {planId === "standard" && <h3 className={styles.dialogSubheading}>Standard Plan additions</h3>}
      {planId === "premium" && <>
        <h3 className={styles.dialogSubheading}>Additional features from the Standard Plan</h3>
        <FeatureTable features={standardFeatures} label="Standard Plan features included in Premium" />
        <h3 className={styles.dialogSubheading}>Premium additions</h3>
      </>}
      <FeatureTable
        features={planId === "basic" ? basicFeatures : planId === "standard" ? standardFeatures : premiumFeatures}
        label={`${planId} plan features`}
      />
      <ul className={styles.dialogNotes}>
        {planId !== "basic" && <li>PDF creation is calculated at ₹100 per article by default; an annual option is available in Add-ons.</li>}
        {planId === "premium" && <li>The included indexing service can be selected as Google Scholar or DOAJ. Inclusion is not guaranteed by either service.</li>}
        <li>ISSN approval is decided by the issuing authority.</li>
        <li>Prices include applicable taxes. External provider transaction fees, if any, are separate.</li>
      </ul>
    </div>
  );
}

export default function PricingCalculator() {
  const router = useRouter();
  const [popup, setPopup] = useState<Popup>(null);
  const [selectedPlanId, setSelectedPlanId] = useState<PlanId>("standard");
  const [selectedAddons, setSelectedAddons] = useState<Record<PlanId, string[]>>({ basic: [], standard: [], premium: [] });
  const [emailCounts, setEmailCounts] = useState<Record<PlanId, number>>({ basic: 0, standard: 0, premium: 0 });
  const [logoChoices, setLogoChoices] = useState<Record<PlanId, LogoChoice>>({ basic: "none", standard: "three", premium: "three" });
  const [indexingChoices, setIndexingChoices] = useState<Record<PlanId, IndexingChoice>>({ basic: "none", standard: "none", premium: "google" });
  const [pdfChoices, setPdfChoices] = useState<Record<PlanId, PdfChoice>>({ basic: "none", standard: "none", premium: "none" });
  const dialogRef = useRef<HTMLDialogElement>(null);
  const popupPlan = popup ? plans.find((plan) => plan.id === popup.planId) : undefined;
  const selectedPlan = plans.find((plan) => plan.id === selectedPlanId)!;

  function openPopup(planId: PlanId, view: View) {
    if (view === "addons") setSelectedPlanId(planId);
    setPopup({ planId, view });
    if (!dialogRef.current?.open) dialogRef.current?.showModal();
  }

  function closePopup() {
    dialogRef.current?.close();
    setPopup(null);
  }

  function toggleAddon(planId: PlanId, addonId: string) {
    setSelectedAddons((current) => {
      const currentPlanAddons = current[planId];
      return {
        ...current,
        [planId]: currentPlanAddons.includes(addonId)
          ? currentPlanAddons.filter((id) => id !== addonId)
          : [...currentPlanAddons, addonId],
      };
    });
  }

  function updateEmailCount(planId: PlanId, value: string) {
    const parsed = Number.parseInt(value, 10);
    setEmailCounts((current) => ({ ...current, [planId]: Number.isFinite(parsed) ? Math.min(100, Math.max(0, parsed)) : 0 }));
  }

  function priceBreakdownForPlan(planId: PlanId): PriceBreakdown {
    const plan = plans.find((item) => item.id === planId)!;
    const selected = new Set(selectedAddons[planId]);
    const firstYearLines: PriceLine[] = [{
      label: `${plan.name} annual plan fee`,
      amount: plan.fixedFirstYear,
      billing: "annual",
    }];
    const articleRates: PriceLine[] = [];

    function addAnnualCharge(label: string, amount: number) {
      firstYearLines.push({ label, amount, billing: "annual" });
    }

    function addArticleRate(label: string, amount: number) {
      articleRates.push({ label, amount, billing: "per-article" });
    }

    if (pdfChoices[planId] === "annual") {
      addAnnualCharge("Manuscript-to-PDF annual option", 2499);
    }

    for (const addon of addonsByPlan[planId]) {
      if (!selected.has(addon.id)) continue;
      if (addon.billing === "crossref") {
        firstYearLines.push({
          label: `${addon.name} setup`,
          amount: addon.setupAmount ?? 0,
          billing: "one-time",
        });
        // addArticleRate("Crossref DOI", addon.amount);
      } else if (addon.billing === "annual") {
        addAnnualCharge(addon.name, addon.amount);
      } else {
        firstYearLines.push({ label: addon.name, amount: addon.amount, billing: "one-time" });
      }
    }
    if (emailCounts[planId] > 0) {
      addAnnualCharge(
        planId === "premium" ? "Additional email addresses" : "New email setup",
        emailCounts[planId] * 1599,
      );
    }
    if (logoChoices[planId] === "three" && planId === "basic") {
      firstYearLines.push({ label: "Logo design — 3 logos", amount: 599, billing: "one-time" });
    } else if (logoChoices[planId] === "five") {
      firstYearLines.push({
        label: planId === "basic" ? "Logo design — 5 logos" : "Upgrade logo design to 5 logos",
        amount: planId === "basic" ? 799 : 200,
        billing: "one-time",
      });
    }
    if (indexingChoices[planId] === "google" && planId !== "premium") {
      firstYearLines.push({
        label: "Google indexing",
        amount: 4999,
        billing: "one-time",
      });
    } else if (indexingChoices[planId] === "doaj" && planId !== "premium") {
      firstYearLines.push({ label: "DOAJ indexing", amount: 5999, billing: "one-time" });
    } else if (indexingChoices[planId] === "both") {
      firstYearLines.push({
        label: planId === "premium" ? "Indexing upgrade — both services" : "Indexing — both services",
        amount: planId === "premium" ? 4000 : 9999,
        billing: "one-time",
      });
    }

    if (planId === "basic" && pdfChoices.basic === "per-article") {
      addArticleRate("Manuscript-to-PDF creation", 100);
    }

    const firstYearFixed = firstYearLines.reduce((total, line) => total + line.amount, 0);
    return {
      firstYearLines,
      articleRates,
      firstYearFixed,
    };
  }

  const selectedBreakdown = priceBreakdownForPlan(selectedPlanId);
  const selectedFixedAddonLines = selectedBreakdown.firstYearLines.slice(1);
  const selectedAddonLines = [
    ...selectedFixedAddonLines,
    ...(selectedPlanId === "basic" ? selectedBreakdown.articleRates : []),
  ];

  function formattedLinePrice(line: PriceLine) {
    if (line.billing === "annual") return `${formatPrice(line.amount)}/year`;
    if (line.billing === "per-article") return `${formatPrice(line.amount)}/article`;
    return `${formatPrice(line.amount)} one-time`;
  }

  return (
    <div className={styles.pricing}>
      <section className={styles.intro} aria-labelledby="pricing-title">
        <span className={styles.introEyebrow}>Journal publishing plans</span>
        <h1 id="pricing-title">Choose a plan for your journal</h1>
        <p>Select a plan and tailor it to your journal with optional add-ons.</p>
        <span className={styles.taxNote}>All prices are in Indian rupees (₹) and include applicable taxes.</span>
      </section>

      <section className={styles.plansSection} aria-label="Journal plans">
        <div className={styles.planGrid}>
          {plans.map((plan) => (
            <article className={`${styles.planCard} ${plan.id === "standard" ? styles.recommended : ""} ${plan.id === selectedPlanId ? styles.selected : ""}`} key={plan.id}>
              {plan.id === "standard" && <span className={styles.recommendedTag}>Popular choice</span>}
              <div className={styles.planTop}>
                <div>
                  <h2>{plan.name}</h2>
                  <p>{plan.id === "basic" ? "A clear starting point" : plan.id === "standard" ? "More services for a growing journal" : "A fuller publishing toolkit"}</p>
                </div>
                <label className={styles.planSelect} title={`Select ${plan.name}`}>
                  <input
                    type="radio"
                    name="pricing-plan"
                    aria-label={`Select ${plan.name}`}
                    checked={plan.id === selectedPlanId}
                    onChange={() => setSelectedPlanId(plan.id)}
                  />
                </label>
              </div>
              <div
                className={`${styles.planPricing} ${styles.annualPlanPricing}`}
                aria-label={`${plan.name} pricing`}
              >
                <div className={`${styles.planPricePeriod} ${styles.annualPlanPrice}`}>
                  <span>Annual plan fee</span>
                  <strong>{formatPrice(plan.fixedFirstYear)}/year</strong>
                </div>
              </div>
              <p className={styles.planPricingNote}>
                {plan.id === "basic"
                  ? "Optional add-ons may add annual or one-time charges."
                  : "Optional add-ons may add annual or one-time charges."}
              </p>
              <ul className={styles.planHighlights}>{plan.highlights.map((highlight) => <li key={highlight}>{highlight}</li>)}</ul>
              <div className={styles.planActions}>
                <button type="button" className={`${styles.planLink} ${styles.primaryLink}`} onClick={() => openPopup(plan.id, "details")}>Detailed plan</button>
                <button type="button" className={`${styles.planLink} ${styles.secondaryLink}`} onClick={() => openPopup(plan.id, "addons")}>Add-ons</button>
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className={styles.estimateSummary} aria-labelledby="estimate-summary-title" aria-live="polite">
        <div className={styles.estimateHeading}>
          <div>
            <span className={styles.introEyebrow}>Your selection</span>
            <h2 id="estimate-summary-title">{selectedPlan.name}</h2>
          </div>
        </div>
        <div className={styles.estimateDetails}>
          <div className={styles.estimatePlanCost}>
            <span>Plan cost</span>
            <strong>
              {formatPrice(selectedPlan.fixedFirstYear)}
              /year
            </strong>
          </div>
          <div className={styles.estimateAddonSection}>
            <h3>Add-ons</h3>
            {selectedAddonLines.length > 0 ? (
              <ul className={styles.estimateAddonList}>
                {selectedAddonLines.map((line, index) => (
                  <li key={`${line.label}-${index}`}>
                    <span>{line.label}</span>
                    <strong>{formattedLinePrice(line)}</strong>
                  </li>
                ))}
              </ul>
            ) : (
              <p className={styles.noEstimateAddons}>No add-ons selected</p>
            )}
          </div>
          <div className={styles.estimateTotal}>
            <span>First-year total <small>Fixed charges, including applicable taxes</small></span>
            <strong>{formatPrice(selectedBreakdown.firstYearFixed)}</strong>
          </div>
          {selectedBreakdown.articleRates.length > 0 && <p className={styles.usageNote}>Usage-based charges: {selectedBreakdown.articleRates.map((line) => `${line.label} ${formattedLinePrice(line)}`).join(" ? ")}. These are billed separately based on actual usage.</p>}
          <div className={styles.checkoutAction}>
            <p>Review your bill and payment options on the next page.</p>
            <button type="button" className={`${styles.planLink} ${styles.primaryLink}`} onClick={() => {
              sessionStorage.setItem("journalsetu-pricing-selection", JSON.stringify({ plan: selectedPlan.name, lines: selectedBreakdown.firstYearLines, articleRates: selectedBreakdown.articleRates }));
              router.push("/pricing/checkout");
            }}>Continue to payment <span aria-hidden="true">?</span></button>
          </div>
        </div>
      </section>

      <dialog
        ref={dialogRef}
        className={styles.planDialog}
        aria-labelledby="plan-dialog-title"
        onClose={() => setPopup(null)}
        onClick={(event) => {
          if (event.target === dialogRef.current) closePopup();
        }}
      >
        {popup && popupPlan && (
          <div className={styles.dialogContent}>
            <header className={styles.dialogHeader}>
              <div>
                <span className={styles.introEyebrow}>{popupPlan.name}</span>
                <h2 id="plan-dialog-title">{popup.view === "details" ? "Detailed plan" : "Add-ons"}</h2>
                <p>{popup.view === "details" ? "Features and what they mean." : "Select optional services. First-year and annual renewal charges update on the pricing page."}</p>
              </div>
              <button type="button" className={styles.dialogClose} aria-label="Close popup" onClick={closePopup}>×</button>
            </header>
            <div className={styles.dialogScroll}>
              {popup.view === "details" ? <PlanDetails planId={popup.planId} /> : (
                <div className={styles.addonOptions}>
                  <div className={styles.addonGrid}>
                    {addonsByPlan[popup.planId].map((addon) => {
                      const checked = selectedAddons[popup.planId].includes(addon.id);
                      return (
                        <article className={`${styles.addonCard} ${checked ? styles.addonSelected : ""}`} key={addon.id}>
                          <label className={styles.addonChoice}>
                            <input type="checkbox" checked={checked} onChange={() => toggleAddon(popup.planId, addon.id)} />
                            <span className={styles.addonCopy}>
                              <strong>{addon.name}</strong>
                              <span>{addonPriceDescription(addon)}</span>
                              <small>{addon.description}</small>
                            </span>
                          </label>
                        </article>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
            <footer className={styles.dialogFooter}>
              <button type="button" className={styles.dialogDone} onClick={closePopup}>Close</button>
            </footer>
          </div>
        )}
      </dialog>
    </div>
  );
}
