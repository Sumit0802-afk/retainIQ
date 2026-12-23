"use client";

import { useDeferredValue, useState, type ReactNode } from "react";
import Link from "next/link";
import { Download, Search, Users } from "lucide-react";
import { toast } from "sonner";
import { Avatar } from "@/components/customers/avatar";
import { PlanBadge, RiskBadge } from "@/components/customers/badges";
import { OfferDialog } from "@/components/customers/offer-dialog";
import { HEALTH } from "@/components/dashboard/health-bands";
import { DataTable, Pagination, type Column } from "@/components/tables/data-table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/form";
import { Async, EmptyState, Skeleton } from "@/components/ui/states";
import { useResource } from "@/hooks/use-resource";
import { downloadCsv } from "@/lib/download";
import { formatCurrency, formatDate } from "@/lib/format";
import { RISK_LABELS } from "@/lib/labels";
import { exportDashboardCustomers, getDashboardCustomers } from "@/services/dashboard";
import type { SortState } from "@/types";
import type { CustomerList, DashboardCustomer, DashboardFilters, DashboardSortKey } from "@/types/dashboard";

const EXPORT_COLUMNS = [
  { key: "id", label: "Customer ID" }, { key: "name", label: "Name" }, { key: "company", label: "Company" }, { key: "email", label: "Email" }, { key: "plan", label: "Plan" },
  { key: "industry", label: "Industry" }, { key: "status", label: "Status" }, { key: "signupDate", label: "Customer since" }, { key: "cancelledDate", label: "Cancelled on" },
  { key: "risk", label: "Leaving risk (%)" }, { key: "riskLevel", label: "Risk level" }, { key: "mrr", label: "Monthly revenue (INR)" }, { key: "revenueAtRisk", label: "Revenue at risk (INR a month)" },
  { key: "ltv", label: "LTV (INR)" }, { key: "health", label: "Health (0 to 100)" }, { key: "mainReason", label: "Main reason" }, { key: "mainReasonDetail", label: "Detail" },
  { key: "lastActiveDate", label: "Last active" }, { key: "nextStep", label: "Recommended action" },
];

/** Downloads every customer on a list, not only the page on screen. */
export async function exportCustomers(filters: DashboardFilters, list: CustomerList, name: string) {
  try {
    const rows = await exportDashboardCustomers(filters, list);
    if (!rows.length) return void toast.info("There are no customers on this list to export.");
    downloadCsv(name, EXPORT_COLUMNS, rows.map((c) => ({
      ...Object.fromEntries(EXPORT_COLUMNS.map(({ key }) => [key, (c as unknown as Record<string, string | number | null>)[key] ?? ""])),
      // Someone who has left has no current score.
      risk: c.cancelledDate ? "" : +(c.churnProbability * 100).toFixed(1), riskLevel: c.cancelledDate ? "" : RISK_LABELS[c.riskBand],
      revenueAtRisk: +c.revenueAtRisk.toFixed(2), ltv: +c.ltv.toFixed(2),
    })));
    toast.success(`${rows.length.toLocaleString("en-IN")} ${rows.length === 1 ? "customer" : "customers"} exported.`);
  } catch (error) {
    toast.error(error instanceof Error ? error.message : "The list wasn't exported. Try again.");
  }
}

interface CustomerTableProps {
  filters: DashboardFilters;
  /** Give the table a key that changes with these, so that a new list starts on page 1. */
  list: CustomerList;
  /** Part of the name of an exported file. */
  name: string;
  /** Shown beside the search box. */
  controls?: ReactNode;
  canEdit?: boolean;
  pageSize?: number;
}

/** Customers with their risk, value and next step. Searches, sorts and pages on the server. */
export function CustomerTable({ filters, list, name, controls, canEdit, pageSize = 8 }: CustomerTableProps) {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState<SortState<DashboardSortKey>>({ key: list.sort ?? "churnProbability", direction: list.direction ?? "desc" });
  const [offering, setOffering] = useState<DashboardCustomer | null>(null);
  const [exporting, setExporting] = useState(false);
  const term = useDeferredValue(search.trim());
  const query: CustomerList = { ...list, search: term || undefined, sort: sort.key, direction: sort.direction };
  const resource = useResource(getDashboardCustomers, { filters, list: { ...query, page, pageSize } });

  const columns: Column<DashboardCustomer, DashboardSortKey | "reason" | "next" | "plan" | "action">[] = [
    { key: "name", header: "Customer", mobile: "title", sortValue: (c) => c.name, cell: (c) => (
      <Link href={`/customers/${c.id}`} className="group flex min-w-0 max-w-60 items-center gap-3 rounded-md">
        <Avatar name={c.name} />
        <span className="min-w-0">
          <span className="block truncate font-medium leading-snug underline-offset-4 group-hover:underline">{c.name}</span>
          <span className="block truncate text-sm text-subtle">{c.id} · {c.company}</span>
        </span>
      </Link>
    ) },
    { key: "churnProbability", header: "Leaving risk", cell: (c) => <RiskBadge customer={c} />, sortValue: (c) => c.churnProbability },
    { key: "plan", header: "Plan", cell: (c) => <PlanBadge plan={c.plan} />, className: "hidden @7xl:table-cell", mobile: "hidden" },
    { key: "ltv", header: "LTV", numeric: true, cell: (c) => formatCurrency(c.ltv), sortValue: (c) => c.ltv },
    { key: "revenueAtRisk", header: "Revenue at risk", numeric: true, cell: (c) => (c.cancelledDate ? "None" : <>{formatCurrency(c.revenueAtRisk)}<span className="block text-sm text-subtle">of {formatCurrency(c.mrr)}</span></>), sortValue: (c) => c.revenueAtRisk },
    { key: "reason", header: "Main reason", cell: (c) => (c.cancelledDate ? "None" : <span title={c.mainReasonDetail || undefined}>{c.mainReason ?? "No single factor"}{c.mainReasonDetail && <span className="hidden max-w-56 truncate text-sm text-subtle @6xl:block">{c.mainReasonDetail}</span>}<span className="hidden max-w-44 text-sm text-subtle @4xl:block @5xl:hidden">{c.nextStep}</span></span>) },
    { key: "health", header: "Health", cell: (c) => (c.health === null || !c.healthBand ? <span className="text-subtle">None</span> : <Badge tone={HEALTH[c.healthBand].tone} className="tabular">{c.health}<span className="sr-only"> {HEALTH[c.healthBand].label}</span></Badge>), sortValue: (c) => c.health ?? -1, className: "hidden @6xl:table-cell", mobile: "hidden" },
    { key: "lastActiveDays", header: "Last active", cell: (c) => <span className="whitespace-nowrap">{c.cancelledDate ? `Left ${formatDate(c.cancelledDate)}` : c.lastActiveDate ? formatDate(c.lastActiveDate) : "No activity yet"}</span>, sortValue: (c) => c.lastActiveDays, className: "hidden @3xl:table-cell", mobile: "hidden" },
    { key: "next", header: "Recommended action", cell: (c) => <span className="block min-w-32 @5xl:max-w-52">{c.nextStep}</span>, className: "hidden @5xl:table-cell" },
    { key: "action", header: "Actions", mobile: "action", cell: (c) => (
      <span className="inline-flex gap-1.5">
        {canEdit && !c.cancelledDate && <Button variant="outline" size="sm" aria-label={`Prepare an offer for ${c.name}`} onClick={() => setOffering(c)}>Offer</Button>}
        <Button asChild variant="ghost" size="sm" className="hidden @7xl:inline-flex"><Link href={`/customers/${c.id}`} aria-label={`View the profile of ${c.name}`}>Profile</Link></Button>
      </span>
    ) },
  ];

  async function runExport() {
    setExporting(true);
    await exportCustomers(filters, query, name);
    setExporting(false);
  }

  return (
    <div className="@container">
      <div className="flex flex-wrap items-center gap-2 px-5 pb-3">
        <div className="relative w-full @lg:w-64">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-subtle" aria-hidden />
          <Input type="search" maxLength={100} aria-label="Search these customers" value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Name, company, email or ID" className="pl-9" />
        </div>
        {controls}
        <Button variant="outline" className="ml-auto" disabled={exporting || !resource.data?.total} onClick={() => void runExport()}><Download />{exporting ? "Exporting" : "Export list"}</Button>
      </div>
      <Async resource={resource} skeleton={<div className="grid gap-2 px-5 pb-5">{Array.from({ length: Math.min(pageSize, 6) }, (_, i) => <Skeleton key={i} className="h-12 rounded-lg bg-raised" />)}</div>}>
        {(data) => (
          <div className="border-t">
            <DataTable
              caption="Customers"
              columns={columns}
              rows={data.rows}
              rowKey={(c) => c.id}
              sort={sort as SortState<DashboardSortKey | "reason" | "next" | "plan" | "action">}
              onSortChange={(next) => { setSort(next as SortState<DashboardSortKey>); setPage(1); }}
              rowClassName={(c) => !c.cancelledDate && (c.riskBand === "critical" ? "bg-critical/6 shadow-[inset_3px_0_0_var(--critical)]" : c.riskBand === "high" && "bg-serious/5 shadow-[inset_3px_0_0_var(--serious)]")}
              empty={<EmptyState icon={Users} title="No customers match" description={term ? "Try a different search." : "Nobody on this list with the filters you chose."} />}
            />
            {data.total > 0 && <Pagination page={data.page} pageSize={data.pageSize} total={data.total} noun={data.total === 1 ? "customer" : "customers"} onPageChange={setPage} />}
          </div>
        )}
      </Async>
      <OfferDialog customer={offering} onClose={() => setOffering(null)} />
    </div>
  );
}

