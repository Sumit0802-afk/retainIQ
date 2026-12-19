import type { Metadata } from "next";
import { ChurnView } from "@/components/analytics/churn-view";

export const metadata: Metadata = { title: "Leaving Risk" };

export default function Page() {
  return <ChurnView />;
}
