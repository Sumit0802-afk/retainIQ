import type { Metadata } from "next";
import { LtvView } from "@/components/analytics/ltv-view";

export const metadata: Metadata = { title: "LTV Analytics" };

export default function Page() {
  return <LtvView />;
}
