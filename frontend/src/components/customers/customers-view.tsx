"use client";

import { useEffect, useRef } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import { Search, Users, X } from "lucide-react";
import { CustomerCell } from "@/components/customers/customer-cell";
import { PlanBadge, RiskBadge, StatusBadge } from "@/components/customers/badges";
import { PageHeader } from "@/components/layout/page-header";
import { DataTable, Pagination, type Column } from "@/components/tables/data-table";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/form";
import { Select } from "@/components/ui/select";
import { Async, EmptyState, Skeleton } from "@/components/ui/states";
import { useResource } from "@/hooks/use-resource";
import { formatCurrency, formatDate, formatNumber } from "@/lib/format";
import { RISK_LABELS, STATUS_LABELS } from "@/lib/labels";
import { getCustomers } from "@/services/customers";
import type { Customer, CustomerQuery, CustomerSortKey, CustomerStatus, Plan, RiskBand, SegmentId } from "@/types";

const PLAN_OPTIONS = [{ value: "all", label: "All plans" }, { value: "Premium", label: "Premium" }, { value: "Business", label: "Business" }, { value: "Free", label: "Free" }];
const STATUS_OPTIONS = [{ value: "all", label: "All statuses" }, { value: "current", label: "Not cancelled" }, ...Object.entries(STATUS_LABELS).map(([value, label]) => ({ value, label }))];
const RISK_OPTIONS = [{ value: "all", label: "All risk levels" }, ...Object.entries(RISK_LABELS).map(([value, label]) => ({ value, label: `${label} risk` }))];
const SEGMENT_OPTIONS = [
  { value: "all", label: "All segments" }, { value: "high-value", label: "High value" }, { value: "at-risk", label: "At risk" },
  { value: "power-users", label: "Power users" }, { value: "steady", label: "Steady" }, { value: "drifting", label: "Drifting" }, { value: "dormant", label: "Dormant" },
];
const SIZE_OPTIONS = ["10", "25", "50"].map((value) => ({ value, label: `${value} rows` }));

const columns: Column<Customer, CustomerSortKey | "billing">[] = [
  { key: "name", header: "Customer", mobile: "title", cell: (c) => <CustomerCell customer={c} />, sortValue: (c) => c.name },
  { key: "status", header: "Status", cell: (c) => <StatusBadge status={c.status} />, sortValue: (c) => c.status },
  { key: "plan", header: "Plan", cell: (c) => <PlanBadge plan={c.plan} />, sortValue: (c) => c.plan },
  { key: "billing", header: "Billing", cell: (c) => (c.mrr ? `${c.billingCycle}${c.seats > 1 ? `, ${c.seats} seats` : ""}` : "None"), className: "hidden @6xl:table-cell" },
  { key: "mrr", header: "Monthly revenue", numeric: true, cell: (c) => formatCurrency(c.mrr), sortValue: (c) => c.mrr },
  { key: "churnProbability", header: "Leaving risk", cell: (c) => <RiskBadge customer={c} />, sortValue: (c) => c.churnProbability },
  { key: "ltv", header: "LTV", numeric: true, cell: (c) => formatCurrency(c.ltv), sortValue: (c) => c.ltv },
  { key: "signupDate", header: "Customer since", numeric: true, mobile: "hidden", cell: (c) => formatDate(c.signupDate), sortValue: (c) => c.signupDate, className: "hidden @5xl:table-cell whitespace-nowrap" },
];

const SORT_KEYS = columns.filter((c) => c.sortValue).map((c) => ({ value: c.key }));
/** The API's limit. */
const MAX_SEARCH = 100;

/** Links can be mistyped or out of date, so an unknown value falls back to the default instead of an error. */
const known = (value: string | null, options: { value: string }[], fallback: string) => (options.some((o) => o.value === value) ? value! : fallback);

type FilterKey = "search" | "plan" | "status" | "risk" | "segment";
const FILTERS: FilterKey[] = ["search", "plan", "status", "risk", "segment"];

/** Filters live in the URL, so links, refresh and the back button all keep them. */
export function CustomersView() {
  const params = useSearchParams();
  const pathname = usePathname();
  const searchInput = useRef<HTMLInputElement>(null);
  const term = (params.get("search") ?? "").slice(0, MAX_SEARCH);

  const query: CustomerQuery = {
    search: term,
    plan: known(params.get("plan"), PLAN_OPTIONS, "all") as Plan | "all",
    status: known(params.get("status"), STATUS_OPTIONS, "all") as CustomerQuery["status"],
    risk: known(params.get("risk"), RISK_OPTIONS, "all") as RiskBand | "all",
    segment: known(params.get("segment"), SEGMENT_OPTIONS, "all") as SegmentId | "all",
    sort: { key: known(params.get("sort"), SORT_KEYS, "churnProbability") as CustomerSortKey, direction: params.get("dir") === "asc" ? "asc" : "desc" },
    page: Math.max(1, Number(params.get("page")) || 1),
    pageSize: [25, 50].includes(Number(params.get("size"))) ? Number(params.get("size")) : 10,
  };
  const resource = useResource(getCustomers, query);
  const filtered = FILTERS.some((key) => query[key] && query[key] !== "all");

  function update(changes: Record<string, string | null>) {
    const next = new URLSearchParams(window.location.search);
    if (!("page" in changes)) next.delete("page");
    for (const [key, value] of Object.entries(changes)) {
      if (!value || value === "all") next.delete(key);
      else next.set(key, value);
    }
    const text = next.toString();
    window.history.replaceState(null, "", text ? `${pathname}?${text}` : pathname);
  }

  useEffect(() => {
    const input = searchInput.current;
    if (input && document.activeElement !== input) input.value = term;
  }, [term]);

  function clear() {
    if (searchInput.current) searchInput.current.value = "";
    update(Object.fromEntries(FILTERS.map((key) => [key, null])));
  }

  return (
    <>
      <PageHeader title="Customers" description="Search, filter and open any customer, including those who have cancelled." />
      <Card>
        <div className="flex flex-wrap items-center gap-2 border-b p-4">
          <div className="relative w-full sm:w-72">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-subtle" aria-hidden />
            <Input ref={searchInput} type="search" maxLength={MAX_SEARCH} aria-label="Search customers" defaultValue={term} onChange={(event) => update({ search: event.target.value })} placeholder="Name, company, email or ID" className="pl-9" />
          </div>
          <Select aria-label="Plan" value={query.plan ?? "all"} onValueChange={(v) => update({ plan: v })} options={PLAN_OPTIONS as { value: Plan | "all"; label: string }[]} />
          <Select aria-label="Status" value={query.status ?? "all"} onValueChange={(v) => update({ status: v })} options={STATUS_OPTIONS as { value: CustomerStatus | "current" | "all"; label: string }[]} />
          <Select aria-label="Risk level" value={query.risk ?? "all"} onValueChange={(v) => update({ risk: v })} options={RISK_OPTIONS as { value: RiskBand | "all"; label: string }[]} />
          <Select aria-label="Segment" value={query.segment ?? "all"} onValueChange={(v) => update({ segment: v })} options={SEGMENT_OPTIONS as { value: SegmentId | "all"; label: string }[]} />
          {filtered && <Button variant="ghost" size="sm" onClick={clear}><X />Clear filters</Button>}
        </div>
        <Async resource={resource} skeleton={<div className="grid gap-2 p-5">{Array.from({ length: 10 }, (_, i) => <Skeleton key={i} className="h-11 rounded-lg bg-raised" />)}</div>}>
          {(data) => (
            <>
              <div className="flex items-center justify-between gap-3 px-5 py-2.5 text-sm">
                <p className="text-muted-foreground">{formatNumber(data.total)} {data.total === 1 ? "customer" : "customers"}{filtered ? " match your filters" : ""}</p>
                <Select aria-label="Rows per page" value={String(query.pageSize)} onValueChange={(v) => update({ size: v === "10" ? null : v })} options={SIZE_OPTIONS} className="h-8" />
              </div>
              <div className="border-t">
                <DataTable
                  caption="Customers"
                  columns={columns}
                  rows={data.rows}
                  rowKey={(c) => c.id}
                  sort={query.sort}
                  onSortChange={(sort) => update({ sort: sort.key, dir: sort.direction })}
                  empty={<EmptyState icon={Users} title="No customers match" description="Remove a filter or try a different search." action={<Button variant="outline" onClick={clear}>Clear filters</Button>} />}
                />
              </div>
              {data.total > 0 && <Pagination page={data.page} pageSize={data.pageSize} total={data.total} noun="customers" onPageChange={(page) => update({ page: String(page) })} />}
            </>
          )}
        </Async>
      </Card>
    </>
  );
}
