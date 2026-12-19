"use client";

import { useState } from "react";
import { CustomerCell } from "@/components/customers/customer-cell";
import { OfferDialog } from "@/components/customers/offer-dialog";
import { PlanBadge, RiskBadge } from "@/components/customers/badges";
import { DataTable, type Column } from "@/components/tables/data-table";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/states";
import { formatCurrency } from "@/lib/format";
import type { Customer, SortState } from "@/types";

interface RiskTableProps {
  customers: Customer[];
  /** Leaves out plan, revenue and main factor for small cards. */
  compact?: boolean;
  sort?: SortState;
  onSortChange?: (sort: SortState) => void;
}

/** At-risk customers with an action to make an offer. */
export function RiskTable({ customers, compact, sort, onSortChange }: RiskTableProps) {
  const [offering, setOffering] = useState<Customer | null>(null);
  const columns: Column<Customer>[] = [
    { key: "name", header: "Customer", mobile: "title", cell: (c) => <CustomerCell customer={c} />, sortValue: compact ? undefined : (c) => c.name },
    { key: "churnProbability", header: "Leaving risk", cell: (c) => <RiskBadge customer={c} short={compact} />, sortValue: compact ? undefined : (c) => c.churnProbability },
    ...(compact ? [] : [
      { key: "factor", header: "Main factor", cell: (c) => c.riskDrivers[0].label },
      { key: "plan", header: "Plan", cell: (c) => <PlanBadge plan={c.plan} />, sortValue: (c) => c.plan },
      { key: "mrr", header: "Monthly revenue", numeric: true, cell: (c) => formatCurrency(c.mrr), sortValue: (c) => c.mrr },
    ] satisfies Column<Customer>[]),
    { key: "ltv", header: "LTV", numeric: true, cell: (c) => formatCurrency(c.ltv), sortValue: compact ? undefined : (c) => c.ltv },
    { key: "action", header: "Action", mobile: "action", cell: (c) => <Button variant="outline" size="sm" aria-label={`Make an offer to ${c.name}`} onClick={() => setOffering(c)}>Offer</Button> },
  ];
  return (
    <>
      <DataTable caption="Customers at risk of cancelling" columns={columns} rows={customers} rowKey={(c) => c.id} dense={compact} sort={sort} onSortChange={onSortChange} empty={<EmptyState title="No customers at this risk level" description="Choose another level to see more customers." />} />
      <OfferDialog customer={offering} onClose={() => setOffering(null)} />
    </>
  );
}
