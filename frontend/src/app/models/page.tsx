import type { Metadata } from "next";
import { ModelsView } from "@/components/models/models-view";

export const metadata: Metadata = { title: "Model Monitor" };

export default function Page() {
  return <ModelsView />;
}
