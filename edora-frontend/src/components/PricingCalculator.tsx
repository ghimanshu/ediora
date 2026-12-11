"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import styles from "./PricingCalculator.module.css";

type PlanId = "starter" | "standard" | "premium";
type Billing = "annual" | "one-time" | "per-article" | "per-journal" | "per-application" | "per-email-year" | "free";

type Plan = {
  id: PlanId;
  name: string;
  price: number;
  bestFor: string;
  highlights: string[];
};

type Addon = {
  id: string;
  name: string;
  amount: number;
  priceLabel: string;
  unitLabel?: string;
  quantityLabel?: string;
  setupAmount?: number;
  billing: Billing;
  note?: string;
};

type PlanFeatureGroup = {
  name: string;
  features?: string[];
  featuresByPlan?: Partial<Record<PlanId, string[]>>;
  unavailableFeaturesByPlan?: Partial<Record<PlanId, string[]>>;
  includedIn: PlanId[];
};

const plans: Plan[] = [
  { id: "starter", name: "Starter", price: 9999, bestFor: "Starting a journal", highlights: ["1 journal","Mobile friendly Website", "11 standard pages", "50 articles per year", "2 editorial team members", "5 GB storage", "JournalSetu subdomain"] },
  { id: "standard", name: "Standard", price: 19999, bestFor: "Planning Few Journals", highlights: ["5 journals", "11 standard + 5 custom pages", "100 articles per year", "10 editorial team members", "15 GB storage", "Editable pages", "JournalSetu subdomain"] },
  { id: "premium", name: "Premium", price: 39999, bestFor: "Managing multiple journals", highlights: ["Unlimited journals", "11 standard + unlimited custom pages", "500 articles per year", "Unlimited editorial team members", "50 GB storage", "Publisher branding", "JournalSetu subdomain"] },
];

const allPlanIds: PlanId[] = ["starter", "standard", "premium"];

const additionalFeatureGroups: PlanFeatureGroup[] = [
  {
    name: "Journal Setup",
    includedIn: allPlanIds,
    features: [
      "Mobile friendly Website",
      "Customizable Colors (Fixed Theme)",
      "SEO-Friendly Website Structure",
      "Journal Information Pages",
      "Domain & Hosting Setup",
    ],
  },
  {
    name: "Editor / Publisher Section",
    includedIn: allPlanIds,
    features: [
      "Archive Issues",
      "Add Special Issues",
      "Manage articles",
      "Approve/Reject Manuscript",
      "Add/Invite Reviewer",
      "Get Manuscript reviewed",
      "Publish Manuscripts",
    ],
  },
  {
    name: "Web Pages",
    includedIn: allPlanIds,
    features: [
      "Home",
      "About the Journal",
      "Editor Board",
      "Publication Ethics and Policies",
      "Copyright and Licensing",
      "Generative AI Policy",
      "Disclaimer",
      "Author Guidelines",
      "Plagiarism Policy",
      "Peer Review Policy",
      "Contact Us",
      "Current Issue",
      "Archived Issues",
      "Submission",
    ],
  },
  {
    name: "Author Section",
    includedIn: allPlanIds,
    features: ["Registration", "Submit & Track Manuscripts", "Get & submit Revisions"],
  },
  {
    name: "Reviewer Section",
    includedIn: allPlanIds,
    features: [
      "Accepting Invitations",
      "Declining Invitations",
      "Review Manuscripts",
      "Double-Blind Peer Review",
    ],
  },
  {
    name: "Website Features",
    includedIn: allPlanIds,
    features: [
      "Author & Reviewer Registration",
      "Article Views & PDF Download Counts",
      "Article Organization by Title, Author, Keywords, Issue & Pages",
      "Article XML Generation",
      "Separate Abstract & Full-Text HTML Pages",
      "Article Search by Author, Title, Keywords, Volume & Issue",
    ],
  },
  {
    name: "Analytics Report",
    includedIn: ["standard", "premium"],
    features: [
      "Visitor and session overview",
      "Traffic sources and campaign performance",
      "Page views, engagement, and popular content",
      "Device and geographic insights",
      "Event and conversion reporting",
    ],
  },
  {
    name: "Hosting",
    includedIn: allPlanIds,
    featuresByPlan: {
      starter: ["5 GB Disk Space", "One Free Email Account"],
      standard: ["15 GB Disk Space", "One Free Email Account"],
      premium: ["50 GB Disk Space", "One Free Email Account"],
    },
    unavailableFeaturesByPlan: { starter: ["One Free Email Account"] },
  },
];

const addons: Addon[] = [
  { id: "custom-domain", name: "New domain setup", amount: 1499, priceLabel: "one-time per domain", unitLabel: "domain", billing: "one-time" },
  { id: "additional-journal", name: "Additional journal", amount: 9999, priceLabel: "per year", unitLabel: "journal", billing: "annual", note: "All plans" },
  { id: "custom-design", name: "Custom website design", amount: 9999, priceLabel: "one-time", billing: "one-time", note: "All plans" },
  { id: "migration", name: "Migration of existing articles", amount: 4999, priceLabel: "one-time", billing: "one-time", note: "All plans" },
  { id: "payment-integration", name: "Payment integration", amount: 2999, priceLabel: "one-time", billing: "one-time", note: "Listed for Starter and Standard; included in Premium" },
  { id: "crossref", name: "Crossref integration + DOI", amount: 150, priceLabel: "per article", unitLabel: "article", quantityLabel: "DOI articles", setupAmount: 4999, billing: "per-article", note: "Crossref provider fees additional" },
  { id: "zenodo", name: "Zenodo integration + DOI", amount: 49, priceLabel: "per article", unitLabel: "article", quantityLabel: "DOI articles", setupAmount: 999, billing: "per-article", note: "Zenodo provider fees may apply" },
  { id: "issn-assistance", name: "ISSN application assistance", amount: 4999, priceLabel: "per application", billing: "per-application", note: "Approval is not guaranteed" },
  { id: "analytics", name: "Analytics report", amount: 999, priceLabel: "one-time, per journal", billing: "one-time", note: "Users, locations, devices, and pages" },
  { id: "manuscript-pdf", name: "Manuscript to PDF creation", amount: 150, priceLabel: "per article", billing: "per-article", note: "The feature is included in Standard and Premium plans" },
  { id: "email-setup", name: "New email setup", amount: 1499, priceLabel: "per email, per year", unitLabel: "email", billing: "per-email-year" },
];

const includedFeatures = new Set(["payment-integration"]);
const domainAddon = addons.find((addon) => addon.id === "custom-domain")!;

function addonIncludedInPlan(addon: Addon, planId: PlanId) {
  return (planId === "premium" && includedFeatures.has(addon.id))
    || (planId !== "starter" && addon.id === "analytics");
}

function formatPrice(value: number) {
  return `₹${new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(value)}`;
}

function addonAmount(addon: Addon, quantity: number) {
  return (addon.setupAmount ?? 0) + addon.amount * quantity;
}

function addonPriceDescription(addon: Addon) {
  if (addon.amount === 0) return "Free";
  if (addon.setupAmount !== undefined) {
    return `${formatPrice(addon.setupAmount)} one-time setup + ${formatPrice(addon.amount)} per article DOI`;
  }
  return `${formatPrice(addon.amount)} ${addon.priceLabel}`;
}

function addonSummaryDescription(addon: Addon, quantity: number) {
  if (addon.amount === 0) return "No charge";
  const quantityDescription = addon.unitLabel
    ? `${quantity} ${addon.unitLabel}${quantity === 1 ? "" : "s"}`
    : "";
  if (addon.setupAmount !== undefined) {
    return `${formatPrice(addon.setupAmount)} setup + ${quantityDescription} × ${formatPrice(addon.amount)} per article`;
  }
  return `${quantityDescription ? `${quantityDescription} · ` : ""}${addon.priceLabel}`;
}

export default function PricingCalculator() {
  const [selectedPlanId, setSelectedPlanId] = useState<PlanId>("standard");
  const [selectedAddonIds, setSelectedAddonIds] = useState<string[]>([]);
  const [addonQuantities, setAddonQuantities] = useState<Record<string, number>>({});
  const [featurePlanId, setFeaturePlanId] = useState<PlanId | null>(null);
  const featureDialogRef = useRef<HTMLDialogElement>(null);

  const selectedPlan = plans.find((plan) => plan.id === selectedPlanId) ?? plans[1];
  const featurePlan = plans.find((plan) => plan.id === featurePlanId);
  const selectedAddons = addons.filter((addon) => (
    selectedAddonIds.includes(addon.id)
    && !addonIncludedInPlan(addon, selectedPlanId)
  ));
  const addonTotal = selectedAddons.reduce((total, addon) => (
    total + addonAmount(addon, addonQuantities[addon.id] ?? 1)
  ), 0);
  const subtotal = selectedPlan.price + addonTotal;

  function toggleAddon(addon: Addon, included: boolean) {
    if (included) return;
    setSelectedAddonIds((current) => (
      current.includes(addon.id)
        ? current.filter((id) => id !== addon.id)
        : [...current, addon.id]
    ));
  }

  function updateQuantity(id: string, value: string) {
    const parsed = Number.parseInt(value, 10);
    setAddonQuantities((current) => ({
      ...current,
      [id]: Number.isFinite(parsed) ? Math.min(1000, Math.max(1, parsed)) : 1,
    }));
  }

  function showFeatureDetails(planId: PlanId) {
    setFeaturePlanId(planId);
    if (!featureDialogRef.current?.open) featureDialogRef.current?.showModal();
  }

  return (
    <div className={styles.pricing}>
      <section className={styles.intro} aria-labelledby="pricing-title">
        <span className={styles.introEyebrow}>Journal publishing plans</span>
        <h1 id="pricing-title">The Right Plan for Your Journal.</h1>
        <p>Choose the plan that fits your publishing needs.</p>
        <span className={styles.taxNote}>All prices in INR, inclusive of all taxes.</span>
      </section>

      <section className={styles.plansSection} aria-label="Annual journal plans">
        <div className={styles.planGrid}>
          {plans.map((plan) => {
            const selected = plan.id === selectedPlanId;
            return (
              <article
                className={`${styles.planCard} ${plan.id === "standard" ? styles.recommended : ""} ${selected ? styles.selected : ""}`}
                key={plan.id}
              >
                {plan.id === "standard" && <span className={styles.recommendedTag}>Recommended</span>}
                <div className={styles.planTop}>
                  <div>
                    <h3>{plan.name}</h3>
                    <p>{plan.bestFor}</p>
                  </div>
                  <span className={styles.planCheck} aria-hidden="true">{selected ? "✓" : ""}</span>
                </div>
                <p className={styles.planPrice}>{formatPrice(plan.price)}<span> / year</span></p>
                <ul className={styles.planHighlights}>
                  {plan.highlights.map((highlight) => <li key={highlight}>{highlight}</li>)}
                </ul>
                <div className={styles.planActions}>
                  <button
                    type="button"
                    className={styles.addMoreButton}
                    onClick={() => showFeatureDetails(plan.id)}
                  >
                    + Add more features
                  </button>
                  <button
                    type="button"
                    className={selected ? styles.selectedButton : styles.selectButton}
                    aria-pressed={selected}
                    onClick={() => setSelectedPlanId(plan.id)}
                  >
                    {selected ? "Selected plan" : "Choose this plan"}
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      </section>

      <section className={styles.summary} aria-labelledby="summary-heading" aria-live="polite">
        <div className={styles.summaryHeading}>
          <div>
            <span className="eyebrow">Your selection</span>
            <h2 id="summary-heading">Your first-year estimate</h2>
          </div>
        </div>

        <div className={styles.summaryBody}>
          <div className={styles.summaryItems}>
            <div className={styles.breakdownHeading}><span>Price breakdown</span><span>Amount</span></div>
            <div className={styles.summaryLine}>
              <span>{selectedPlan.name} plan <small>Annual</small></span>
              <strong>{formatPrice(selectedPlan.price)}</strong>
            </div>
            {selectedAddons.length > 0 ? selectedAddons.map((addon) => {
              const quantity = addonQuantities[addon.id] ?? 1;
              return (
                <div className={styles.summaryLine} key={addon.id}>
                  <span>
                    {addon.name}
                    <small>{addonSummaryDescription(addon, quantity)}</small>
                  </span>
                  <strong>{formatPrice(addonAmount(addon, quantity))}</strong>
                </div>
              );
            }) : (
              <p className={styles.noAddons}>No paid add-ons selected.</p>
            )}
            <div className={styles.domainOption}>
              <label className={styles.domainChoice}>
                <input type="checkbox" checked={selectedAddonIds.includes(domainAddon.id)} onChange={() => toggleAddon(domainAddon, false)} />
                <span><strong>Add a new domain</strong><small>{formatPrice(domainAddon.amount)} one-time setup per domain</small></span>
              </label>
              {selectedAddonIds.includes(domainAddon.id) && (
                <label className={styles.domainQuantity}>
                  Number of domains
                  <input type="number" min="1" max="1000" value={addonQuantities[domainAddon.id] ?? 1} onChange={(event) => updateQuantity(domainAddon.id, event.target.value)} />
                </label>
              )}
            </div>
          </div>

          <div className={styles.summaryAside}>
            <span className={styles.totalEyebrow}>Estimated first-year total</span>
            <strong className={styles.totalAmount}>{formatPrice(subtotal)}</strong>
            <span className={styles.totalCaption}>Inclusive of all taxes</span>
            <p className={styles.domainNote}>JournalSetu subdomain included</p>
            <Link className={styles.summaryCta} href="/contact">Ask us about this plan <span aria-hidden="true">→</span></Link>
          </div>
        </div>

        <div className={styles.summaryFooter}>
          <p className={styles.disclaimer}>
            These are proposed prices, not a checkout or confirmed quote. External provider fees may apply.
            ISSN assistance does not guarantee approval. Contact us to confirm delivery and final pricing.
          </p>
        </div>
      </section>

      <dialog
        ref={featureDialogRef}
        className={styles.featureDialog}
        aria-labelledby="feature-dialog-title"
        onClose={() => setFeaturePlanId(null)}
        onClick={(event) => {
          if (event.target === featureDialogRef.current) featureDialogRef.current?.close();
        }}
      >
        {featurePlan && (
          <div className={styles.dialogContent}>
            <header className={styles.dialogHeader}>
              <div>
                <span className="eyebrow">Feature catalogue</span>
                <h2 id="feature-dialog-title">More features for {featurePlan.name}</h2>
                <p>Included features are listed by plan; unavailable features are marked.</p>
              </div>
              <button
                type="button"
                className={styles.dialogClose}
                aria-label="Close feature catalogue"
                onClick={() => featureDialogRef.current?.close()}
              >
                ×
              </button>
            </header>
            <div className={styles.dialogScroll}>
              <div className={styles.featureGroups}>
                {additionalFeatureGroups.map((group) => {
                  const features = group.featuresByPlan?.[featurePlan.id] ?? group.features ?? [];
                  const included = group.includedIn.includes(featurePlan.id);
                  return (
                    <section className={styles.featureGroup} key={group.name}>
                      <div className={styles.featureGroupHeading}>
                        <h3>{group.name}</h3>
                        <span className={included ? styles.featureGroupIncluded : styles.featureGroupUnavailable}>
                          {group.name === "Web Pages" ? (featurePlan.id === "starter" ? "NON-EDITABLE" : "EDITABLE") : included ? `${features.filter((feature) => !group.unavailableFeaturesByPlan?.[featurePlan.id]?.includes(feature)).length} features included` : "Not included in this plan"}
                        </span>
                      </div>
                      <ul>
                        {features.map((feature) => {
                          const featureIncluded = included && !group.unavailableFeaturesByPlan?.[featurePlan.id]?.includes(feature);
                          return (
                            <li className={featureIncluded ? styles.featureIncluded : styles.featureUnavailable} key={feature}>
                              <span className={styles.featureStatus} aria-label={featureIncluded ? "Included" : "Not included"}>
                                {featureIncluded ? "✓" : "×"}
                              </span>
                              {feature}
                            </li>
                          );
                        })}
                      </ul>
                    </section>
                  );
                })}
              </div>
              <section className={styles.dialogAddons} aria-labelledby="addons-heading">
                <div className={styles.dialogAddonHeading}>
                  <div>
                    <span className="eyebrow">Optional add-ons</span>
                    <h3 id="addons-heading">Add-on pricing</h3>
                  </div>
                  <p>Select any add-ons and set quantities for per-unit services.</p>
                </div>
                <div className={styles.addonGrid}>
                  {addons.map((addon) => {
                    const included = addonIncludedInPlan(addon, selectedPlanId);
                    const checked = included || selectedAddonIds.includes(addon.id);
                    const quantity = addonQuantities[addon.id] ?? 1;
                    return (
                      <article className={`${styles.addonCard} ${checked ? styles.addonSelected : ""}`} key={addon.id}>
                        <label className={styles.addonChoice}>
                          <input
                            type="checkbox"
                            checked={checked}
                            disabled={included}
                            onChange={() => toggleAddon(addon, included)}
                          />
                          <span className={styles.addonCopy}>
                            <strong>{addon.name}</strong>
                            <span>{addonPriceDescription(addon)}</span>
                            {addon.note && <small>{included ? "Included in your selected plan" : addon.note}</small>}
                          </span>
                        </label>
                        {checked && !included && addon.unitLabel && addon.amount > 0 && (
                          <label className={styles.quantityLabel}>
                            {addon.quantityLabel ?? "Quantity"}
                            <input
                              type="number"
                              min="1"
                              max="1000"
                              value={quantity}
                              onChange={(event) => updateQuantity(addon.id, event.target.value)}
                            />
                          </label>
                        )}
                      </article>
                    );
                  })}
                </div>
              </section>
            </div>
            <footer className={styles.dialogFooter}>
              <button type="button" className={styles.selectButton} onClick={() => featureDialogRef.current?.close()}>
                Done
              </button>
            </footer>
          </div>
        )}
      </dialog>
    </div>
  );
}
