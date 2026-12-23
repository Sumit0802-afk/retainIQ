"use client";

import { useState } from "react";
import { Change, StatStrip } from "@/components/analytics/stat";
import { ChartCard } from "@/components/charts/chart-card";
import { Bars, Legend, LineTrend, MeterList } from "@/components/charts/charts";
import { PLAN_COLORS, RISK_COLORS } from "@/components/charts/colors";
import { RiskTable } from "@/components/customers/risk-table";
import { PageHeader } from "@/components/layout/page-header";
import { RangeSelect } from "@/components/layout/range-select";
import { Pagination } from "@/components/tables/data-table";
import { Card, CardHeader } from "@/components/ui/card";
import { Async } from "@/components/ui/states";
import { Segmented } from "@/components/ui/tabs";
import { useResource } from "@/hooks/use-resource";
import { formatCurrency, formatNumber, formatPercent } from "@/lib/format";
import { RANGE_LABELS, RISK_LABELS, RISK_RANGES } from "@/lib/labels";
import { sum } from "@/lib/utils";
import { getChurn } from "@/services/analytics";
import type { ChurnData, Customer, DateRange, RiskBand, SortState } from "@/types";

const PAGE_SIZE = 10;
type TrendView = "rate" | "count";
type ListFilter = "all" | "critical" | "high";

const SORT_VALUES: Record<string, (c: Customer) => string | number> = {
  name: (c) => c.name, churnProbability: (c) => c.churnProbability, plan: (c) => c.plan, mrr: (c) => c.mrr, ltv: (c) => c.ltv,
};

function RiskLevels({ bands }: { bands: ChurnData["bands"] }) {
  const total = sum(bands, (b) => b.customers);
  return (
    <Card>
      <CardHeader title="Risk levels" description="Current customers by leaving risk" />
      <div className="p-5 pt-4">
        <div className="flex h-3 gap-0.5 overflow-hidden rounded-md" aria-hidden>
          {bands.map((b) => <div key={b.band} style={{ width: `${(total ? b.customers / total : 0) * 100}%`, background: RISK_COLORS[b.band] }} />)}
        </div>
        <dl className="mt-3 divide-y">
          {[...bands].reverse().map((b) => (
            <div key={b.band} className="flex items-center gap-3 py-2.5">
              <span className="size-2.5 shrink-0 rounded-xs" style={{ background: RISK_COLORS[b.band] }} aria-hidden />
              <dt className="min-w-0 flex-1">{RISK_LABELS[b.band]}<span className="block text-sm text-subtle">{RISK_RANGES[b.band]}</span></dt>
              <dd className="tabular text-right"><span className="font-semibold">{formatNumber(b.customers)}</span><span className="block text-sm text-subtle">{formatCurrency(b.mrr)} a month</span></dd>
            </div>
          ))}
        </dl>
      </div>
    </Card>
  );
}

function HighRiskList({ customers }: { customers: Customer[] }) {
  const [filter, setFilter] = useState<ListFilter>("all");
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState<SortState>({ key: "churnProbability", direction: "desc" });
  const value = SORT_VALUES[sort.key];
  const rows = customers
    .filter((c) => filter === "all" || c.riskBand === filter)
    .sort((a, b) => {
      const x = value(a);
      const y = value(b);
      const order = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
      return sort.direction === "asc" ? order : -order;
    });
  return (
    <Card>
      <CardHeader
        title="High-risk customers"
        description="Leaving risk of 15% or more"
        className="pb-3"
        action={<Segmented label="Risk level" value={filter} onValueChange={(v) => { setFilter(v); setPage(1); }} options={[{ value: "all", label: "All" }, { value: "critical", label: "Critical" }, { value: "high", label: "High" }]} />}
      />
      <RiskTable customers={rows.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)} sort={sort} onSortChange={(next) => { setSort(next); setPage(1); }} />
      {rows.length > 0 && <Pagination page={page} pageSize={PAGE_SIZE} total={rows.length} noun="customers" onPageChange={setPage} />}
    </Card>
  );
}

function ChurnContent({ data, range }: { data: ChurnData; range: DateRange }) {
  const [view, setView] = useState<TrendView>("rate");
  const bands: RiskBand[] = ["low", "medium", "high", "critical"];
  return (
    <div className="grid gap-4">
      <StatStrip items={[
        { label: "Monthly leaving rate", value: formatPercent(data.churnRate), note: <Change value={data.churnRate - data.previousChurnRate} unit="pts" higherIsBetter={false} /> },
        { label: "Customers lost", value: formatNumber(data.churned), note: RANGE_LABELS[range] },
        { label: "Monthly revenue lost", value: formatCurrency(data.mrrLost), note: RANGE_LABELS[range] },
        { label: "At risk now", value: formatNumber(data.atRiskCustomers), note: `${formatCurrency(data.atRiskMrr)} a month` },
      ]} />
      <div className="grid gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <ChartCard
          title="Leaving rate over time"
          description={view === "rate" ? "Share of customers lost, scaled to 30 days" : "Customers lost in each interval"}
          action={<Segmented label="Measure" value={view} onValueChange={setView} options={[{ value: "rate", label: "Rate" }, { value: "count", label: "Customers" }]} />}
          table={{ columns: ["Period", "Monthly leaving rate", "Customers lost"], rows: data.trend.map((p) => [p.period, formatPercent(p.churnRate), p.churned]) }}
        >
          {view === "rate"
            ? <LineTrend label="Monthly leaving rate over time" data={data.trend} series={[{ key: "churnRate", label: "Monthly leaving rate", color: "var(--chart-1)" }]} format="percent" tooltipKey="period" fill fromZero height={280} />
            : <Bars label="Customers lost over time" data={data.trend} series={[{ key: "churned", label: "Customers lost", color: "var(--chart-1)" }]} format="number" tooltipKey="period" height={280} />}
        </ChartCard>
        <RiskLevels bands={data.bands} />
      </div>
      <div className="grid gap-4 lg:grid-cols-2 xl:grid-cols-[minmax(0,2fr)_minmax(0,1.3fr)_minmax(0,1fr)]">
        <ChartCard title="Leaving risk distribution" description="Customers at each risk score" className="lg:col-span-2 xl:col-span-1" table={{ columns: ["Risk score", "Customers"], rows: data.distribution.map((b) => [b.period ?? b.label, b.count]) }}>
          <Bars label="Customers by leaving risk score" data={data.distribution} series={[{ key: "count", label: "Customers", color: "var(--good)" }]} colors={data.distribution.map((b) => RISK_COLORS[b.band ?? "low"])} format="number" tooltipKey="period" height={220} />
          <Legend className="mt-3" series={bands.map((band) => ({ label: RISK_LABELS[band], color: RISK_COLORS[band] }))} />
        </ChartCard>
        <Card>
          <CardHeader title="What drives risk" description="Average points added for at-risk customers" />
          <div className="p-5"><MeterList rows={data.drivers.map((d) => ({ label: d.label, value: d.averagePoints, display: `${(d.averagePoints * 100).toFixed(0)} pts`, detail: `${d.customers} customers` }))} /></div>
        </Card>
        <Card>
          <CardHeader title="Leaving rate by plan" description="Monthly rate" />
          <div className="p-5"><MeterList rows={data.byPlan.map((p) => ({ label: p.plan, value: p.churnRate, display: formatPercent(p.churnRate), detail: `${p.churned} lost`, color: PLAN_COLORS[p.plan] }))} /></div>
        </Card>
      </div>
      <HighRiskList customers={data.highRisk} />
    </div>
  );
}

export function ChurnView() {
  const [range, setRange] = useState<DateRange>("90d");
  const resource = useResource(getChurn, range);
  return (
    <>
      <PageHeader title="Leaving Risk" description="See who is leaving, who may be next, and which signals point to it." actions={<RangeSelect value={range} onValueChange={setRange} />} />
      <Async resource={resource}>{(data) => <ChurnContent data={data} range={range} />}</Async>
    </>
  );
}
