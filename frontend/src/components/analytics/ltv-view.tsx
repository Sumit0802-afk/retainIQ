"use client";

import { useState } from "react";
import { StatStrip } from "@/components/analytics/stat";
import { ChartCard } from "@/components/charts/chart-card";
import { Bars, Legend, type Series } from "@/components/charts/charts";
import { PLAN_COLORS } from "@/components/charts/colors";
import { PlanBadge, RiskBadge } from "@/components/customers/badges";
import { CustomerCell } from "@/components/customers/customer-cell";
import { PageHeader } from "@/components/layout/page-header";
import { DataTable, type Column } from "@/components/tables/data-table";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Async } from "@/components/ui/states";
import { useResource } from "@/hooks/use-resource";
import { formatCurrency, formatNumber, formatPercent } from "@/lib/format";
import { sum } from "@/lib/utils";
import { getLtv } from "@/services/analytics";
import type { Customer, LtvData } from "@/types";

const SPLIT: Series[] = [
  { key: "toDate", label: "Revenue to date", color: "var(--chart-1)" },
  { key: "predicted", label: "Next 12 months", color: "var(--chart-2)" },
];
const TIER_OPACITY = [1, 0.65, 0.35];

const columns: Column<Customer>[] = [
  { key: "name", header: "Customer", mobile: "title", cell: (c) => <CustomerCell customer={c} />, sortValue: (c) => c.name },
  { key: "plan", header: "Plan", cell: (c) => <PlanBadge plan={c.plan} />, sortValue: (c) => c.plan },
  { key: "toDate", header: "Revenue to date", numeric: true, cell: (c) => formatCurrency(c.revenueToDate), sortValue: (c) => c.revenueToDate },
  { key: "predicted", header: "Next 12 months", numeric: true, cell: (c) => formatCurrency(c.predictedLtv), sortValue: (c) => c.predictedLtv },
  { key: "ltv", header: "LTV", numeric: true, cell: (c) => <span className="font-semibold">{formatCurrency(c.ltv)}</span>, sortValue: (c) => c.ltv },
  { key: "risk", header: "Leaving risk", cell: (c) => <RiskBadge customer={c} />, sortValue: (c) => c.churnProbability, className: "hidden @3xl:table-cell" },
];

function ValueTiers({ tiers }: { tiers: LtvData["tiers"] }) {
  return (
    <Card>
      <CardHeader title="Customer value tiers" description="Share of total LTV, paying customers" />
      <div className="p-5 pt-4">
        <div className="flex h-10 gap-0.5 overflow-hidden rounded-lg" aria-hidden>
          {tiers.map((t, i) => <div key={t.label} style={{ width: `${t.share * 100}%`, background: "var(--chart-1)", opacity: TIER_OPACITY[i] }} />)}
        </div>
        <dl className="mt-3 divide-y">
          {tiers.map((t, i) => (
            <div key={t.label} className="flex items-center gap-3 py-2.5">
              <span className="size-2.5 shrink-0 rounded-xs" style={{ background: "var(--chart-1)", opacity: TIER_OPACITY[i] }} aria-hidden />
              <dt className="min-w-0 flex-1">{t.label}<span className="block text-sm text-subtle">{t.description}, {formatNumber(t.customers)} customers</span></dt>
              <dd className="tabular text-right"><span className="font-semibold">{formatPercent(t.share, 0)}</span><span className="block text-sm text-subtle">{formatCurrency(t.ltv)}</span></dd>
            </div>
          ))}
        </dl>
      </div>
    </Card>
  );
}

function RevenueContribution({ plans }: { plans: LtvData["byPlan"] }) {
  const total = sum(plans, (p) => p.mrr);
  return (
    <ChartCard title="Revenue contribution by plan" description="Paid so far, and expected over the next 12 months" table={{ columns: ["Plan", "To date", "Next 12 months"], rows: plans.map((p) => [p.plan, formatCurrency(p.toDate), formatCurrency(p.predicted)]) }}>
      <Bars label="Revenue by plan" data={plans.map((p) => ({ ...p, label: p.plan }))} series={SPLIT} format="currency" height={270} />
      <Legend series={SPLIT} className="mt-3" />
      <dl className="mt-4 grid grid-cols-3 gap-3 border-t pt-3">
        {plans.map((p) => (
          <div key={p.plan}><dt className="flex items-center gap-1.5 text-sm text-muted-foreground"><span className="size-2 rounded-xs" style={{ background: PLAN_COLORS[p.plan] }} aria-hidden />{p.plan}</dt><dd className="tabular font-semibold">{formatPercent(total ? p.mrr / total : 0, 0)} <span className="text-sm font-normal text-subtle">of monthly</span></dd></div>
        ))}
      </dl>
    </ChartCard>
  );
}

function LtvContent({ data }: { data: LtvData }) {
  const [showAll, setShowAll] = useState(false);
  return (
    <div className="grid gap-4">
      <StatStrip items={[
        { label: "Average LTV", value: formatCurrency(data.averageLtv), note: "To date plus next 12 months" },
        { label: "Average to date", value: formatCurrency(data.averageToDate), note: "Already paid" },
        { label: "Average predicted", value: formatCurrency(data.averagePredicted), note: "Next 12 months" },
        { label: "Total predicted", value: formatCurrency(data.totalPredicted), note: "Next 12 months, all customers" },
      ]} />
      <div className="grid gap-4 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <ChartCard title="LTV distribution" description="Paying customers in each range" table={{ columns: ["LTV", "Customers"], rows: data.distribution.map((b) => [b.label, b.count]) }}>
          <Bars label="Paying customers by LTV range" data={data.distribution.map((b) => ({ ...b, period: b.label, label: b.label.replace("Under ", "<").replace("Over ", ">").replaceAll("₹", "").replace(" to ", "-") }))} series={[{ key: "count", label: "Customers", color: "var(--chart-1)" }]} format="number" tooltipKey="period" height={280} />
          <p className="mt-1 text-center text-sm text-subtle">LTV in rupees</p>
        </ChartCard>
        <ValueTiers tiers={data.tiers} />
      </div>
      <div className="grid gap-4 min-[1400px]:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <RevenueContribution plans={data.byPlan} />
        <Card>
          <CardHeader title="Most valuable customers" className="pb-2" action={<Button variant="link" size="sm" onClick={() => setShowAll((v) => !v)}>{showAll ? "Show fewer" : "Show 25"}</Button>} />
          <DataTable caption="Most valuable customers" columns={columns} rows={data.top.slice(0, showAll ? 25 : 7)} rowKey={(c) => c.id} initialSort={{ key: "ltv", direction: "desc" }} empty={null} />
        </Card>
      </div>
    </div>
  );
}

export function LtvView() {
  const resource = useResource(getLtv, undefined);
  return (
    <>
      <PageHeader title="LTV Analytics" description="What customers have paid so far, plus what they are expected to pay over the next 12 months." />
      <Async resource={resource}>{(data) => <LtvContent data={data} />}</Async>
    </>
  );
}
