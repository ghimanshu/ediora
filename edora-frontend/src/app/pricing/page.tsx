import type { Metadata } from "next";
import PricingCalculator from "@/components/PricingCalculator";

export const metadata: Metadata = {
  title: "Pricing | JournalSetu",
  description: "Compare JournalSetu journal plans, choose optional add-ons, and estimate your first-year cost.",
};

export default function PricingPage() {
  return <PricingCalculator />;
}
