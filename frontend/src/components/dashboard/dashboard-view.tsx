"use client";

import { useState } from "react";
import Link from "next/link";
import { ChatPanel } from "@/components/assistant/chat-panel";
import { ChartCard } from "@/components/charts/chart-card";
import { Bars, Donut, LineTrend } from "@/components/charts/charts";
import { PLAN_COLORS } from "@/components/charts/colors";
import { RiskTable } from "@/components/customers/risk-table";
import { KpiCard } from "@/components/dashboard/kpi-card";
import { PageHeader } from "@/components/layout/page-header";
import { RangeSelect } from "@/components/layout/range-select";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Async } from "@/components/ui/states";
import { useResource } from "@/hooks/use-resource";
import { formatCurrency, formatNumber, formatPercent } from "@/lib/format";
import { RANGE_LABELS } from "@/lib/labels";
import { DEFAULT_INPUTS } from "@/lib/simulate";
import { useAccount } from "@/lib/session";
import { getDashboard } from "@/services/analytics";
import type { DashboardData, DateRange, TimelinePoint } from "@/types";

const lastSignIn = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" });

function GrowthCard({ growth, range }: { growth: TimelinePoint[]; range: DateRange }) {
  return (
    <ChartCard
      title="Customer growth"
      description={RANGE_LABELS[range]}
      className="@3xl:col-span-2"
      table={{ columns: ["Period", "Customers", "Monthly revenue"], rows: growth.map((p) => [p.period, formatNumber(p.customers), formatCurrency(p.mrr)]) }}
    >
      {/* Two panels on one time axis, because customers and rupees do not share a scale. */}
      <p className="mb-1 text-sm text-muted-foreground">Customers</p>
      <Bars label="Customers over time" data={growth} series={[{ key: "customers", label: "Customers", color: "var(--chart-1)" }]} format="number" tooltipKey="period" height={150} />
      <p className="mb-1 mt-4 text-sm text-muted-foreground">Monthly revenue</p>
      <LineTrend label="Monthly revenue over time" data={growth} series={[{ key: "mrr", label: "Monthly revenue", color: "var(--chart-2)" }]} format="currency" tooltipKey="period" banded height={130} />
    </ChartCard>
  );
}

function PlansCard({ plans, total }: { plans: DashboardData["plans"]; total: number }) {
  return (
    <ChartCard title="Customer segments" description="Current customers by plan" table={{ columns: ["Plan", "Customers", "Share"], rows: plans.map((p) => [p.plan, formatNumber(p.customers), formatPercent(p.share)]) }}>
      <div className="flex flex-1 flex-col justify-center gap-5">
        <Donut label="Share of customers by plan" data={plans.map((p) => ({ label: p.plan, value: p.customers, color: PLAN_COLORS[p.plan] }))} centerValue={formatNumber(total)} centerLabel="customers" />
        <ul className="grid gap-1">
          {plans.map((p) => (
            <li key={p.plan}>
              <Link href={`/segments?segment=${p.plan.toLowerCase()}`} className="-mx-2 flex items-center gap-2.5 rounded-md px-2 py-1 hover:bg-raised">
                <span className="size-2.5 rounded-xs" style={{ background: PLAN_COLORS[p.plan] }} aria-hidden />
                {p.plan}
                <span className="tabular ml-auto font-semibold">{formatPercent(p.share)}</span>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </ChartCard>
  );
}

function RevenueImpactCard({ impact }: { impact: DashboardData["revenueImpact"] }) {
  const { result } = impact;
  return (
    <Card className="flex flex-col">
      <CardHeader title="Revenue impact" description="If you run a campaign for high-risk customers" action={<Button asChild variant="link" size="sm"><Link href="/simulator">Adjust</Link></Button>} />
      <div className="flex flex-1 flex-col justify-between gap-4 p-5 pt-3">
        <div>
          <p className="text-[2.25rem] font-semibold leading-none text-good">{result.netSaved > 0 ? "+" : ""}{formatCurrency(result.netSaved)}</p>
          <p className="mt-1.5 text-muted-foreground">Estimated revenue kept over {DEFAULT_INPUTS.horizonMonths} months, after costs</p>
        </div>
        <LineTrend label="Running total of net revenue kept, by month" data={result.months} series={[{ key: "cumulativeNet", label: "Net so far", color: "var(--good)" }]} format="currency" fill height={130} />
        <p className="text-sm text-subtle">
          Assumes {DEFAULT_INPUTS.reachPercent}% reach, a {DEFAULT_INPUTS.saveRatePercent}% save rate and {DEFAULT_INPUTS.discountPercent}% off for {DEFAULT_INPUTS.discountMonths} months. {formatNumber(impact.atRiskCustomers)} customers are at risk, worth {formatCurrency(impact.atRiskMrr)} a month.
        </p>
      </div>
    </Card>
  );
}

export function DashboardView() {
  const [range, setRange] = useState<DateRange>("30d");
  const resource = useResource(getDashboard, range);
  const { user, lastLogin } = useAccount();

  return (
    <div className="flex gap-5">
      <div className="@container min-w-0 flex-1">
        <PageHeader title={`Welcome back, ${user.name.split(" ")[0]}`} description={lastLogin ? `Your last sign-in was ${lastSignIn.format(new Date(lastLogin.at))}.` : "Here is how your customer base is doing."} actions={<RangeSelect value={range} onValueChange={setRange} />} />
        <Async resource={resource}>
          {(data) => (
            <div className="grid gap-4">
              <div className="grid grid-cols-2 gap-3 sm:gap-4 @3xl:grid-cols-4">{data.kpis.map((kpi) => <KpiCard key={kpi.id} kpi={kpi} range={range} />)}</div>
              <div className="grid gap-4 @3xl:grid-cols-3">
                <GrowthCard growth={data.growth} range={range} />
                <PlansCard plans={data.plans} total={data.kpis[0].value} />
              </div>
              <div className="grid gap-4 @3xl:grid-cols-[minmax(0,11fr)_minmax(0,9fr)]">
                <Card>
                  <CardHeader title="Top at-risk customers" className="pb-2" action={<Button asChild variant="link" size="sm"><Link href="/customers?segment=at-risk">View all</Link></Button>} />
                  <RiskTable customers={data.atRisk} compact />
                </Card>
                <RevenueImpactCard impact={data.revenueImpact} />
              </div>
            </div>
          )}
        </Async>
      </div>
      <aside aria-label="AI Assistant" className="hidden w-80 shrink-0 xl:block">
        <Card className="sticky top-[5.25rem] flex h-[calc(100dvh-6.5rem)] flex-col overflow-hidden"><ChatPanel /></Card>
      </aside>
    </div>
  );
}
