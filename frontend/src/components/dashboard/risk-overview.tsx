"use client";

import { useState } from "react";
import Link from "next/link";
import { useDashboard } from "@/components/dashboard/context";
import { CustomerTable } from "@/components/dashboard/customer-table";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Select } from "@/components/ui/select";

const LISTS = [
  { value: "current", label: "Everyone" }, { value: "high-risk", label: "High risk" }, { value: "medium-risk", label: "Medium risk" }, { value: "low-risk", label: "Low risk" },
  { value: "falling-usage", label: "Falling usage" }, { value: "failed-payments", label: "Failed payments" }, { value: "many-tickets", label: "Many support tickets" }, { value: "quiet-high-value", label: "High value and quiet" },
] as const;

export function RiskOverview() {
  const { scope, canEdit } = useDashboard();
  const [view, setView] = useState<(typeof LISTS)[number]["value"]>("current");
  return (
    <Card>
      <CardHeader title="Customer risk overview" description="Highest leaving risk first. High and critical risk are highlighted." className="pb-4" action={<Button asChild variant="link" size="sm"><Link href="/customers">All customers</Link></Button>} />
      <CustomerTable key={JSON.stringify([scope, view])} filters={scope} list={{ view }} name={view === "current" ? "customers" : view} canEdit={canEdit} controls={<Select aria-label="Which customers" value={view} onValueChange={setView} options={LISTS} />} />
    </Card>
  );
}
