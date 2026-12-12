import type { Metadata } from "next";
import Checkout from "@/components/PricingCheckout";

export const metadata: Metadata = { title: "Review your bill | JournalSetu" };

export default function CheckoutPage() {
  return <Checkout />;
}
