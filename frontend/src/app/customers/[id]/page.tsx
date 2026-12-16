import type { Metadata } from "next";
import { CustomerDetailView } from "@/components/customers/customer-detail-view";

export const metadata: Metadata = { title: "Customer" };

export default async function Page({ params }: PageProps<"/customers/[id]">) {
  const { id } = await params;
  return <CustomerDetailView id={decodeURIComponent(id)} />;
}
