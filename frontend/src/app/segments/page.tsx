import type { Metadata } from "next";
import { SegmentsView } from "@/components/analytics/segments-view";

export const metadata: Metadata = { title: "Segmentation" };

export default function Page() {
  return <SegmentsView />;
}
