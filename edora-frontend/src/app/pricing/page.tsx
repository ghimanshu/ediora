import type { Metadata } from "next";
import PricingCalculator from "@/components/PricingCalculator";

export const metadata: Metadata = {
  title: "Pricing | JournalSetu",
  description: "Compare JournalSetu journal plans, annual package prices, and optional add-ons.",
};

export default function PricingPage() {
  return <PricingCalculator />;
}
