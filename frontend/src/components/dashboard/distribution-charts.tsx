"use client";

import { useState } from "react";
import { ChartCard } from "@/components/charts/chart-card";
import { Bars, Donut } from "@/components/charts/charts";
import { PLAN_COLORS, RISK_COLORS } from "@/components/charts/colors";
import { useDashboard } from "@/components/dashboard/context";
import { Segmented } from "@/components/ui/tabs";
import { formatCurrency, formatNumber, formatPercent } from "@/lib/format";
import { RISK_LABELS, RISK_RANGES } from "@/lib/labels";
import { sum } from "@/lib/utils";
import type { Plan, RiskBand, Segment } from "@/types";

const BAND_VIEWS: Record<RiskBand, string> = { critical: "critical-band", high: "high-band", medium: "medium-risk", low: "low-risk" };

export function RiskDistribution() {
  const { overview, openList } = useDashboard();
  const bands = overview.riskBands;
  const total = sum(bands, (b) => b.customers);
  const open = (index: number) => openList({ title: `${RISK_LABELS[bands[index].band]} risk customers`, description: `Leaving risk ${RISK_RANGES[bands[index].band].toLowerCase()}`, list: { view: BAND_VIEWS[bands[index].band] } });
  return (
    <ChartCard
      title="Risk distribution"
      description="Current customers by leaving risk"
      className="h-full"
      table={{ columns: ["Risk", "Customers", "Share", "Revenue at risk"], rows: bands.map((b) => [RISK_LABELS[b.band], formatNumber(b.customers), formatPercent(total ? b.customers / total : 0), formatCurrency(b.revenueAtRisk)]) }}
      file={{ name: "risk-distribution", columns: [{ key: "band", label: "Risk" }, { key: "customers", label: "Customers" }, { key: "mrr", label: "Monthly revenue (INR)" }, { key: "revenueAtRisk", label: "Revenue at risk (INR a month)" }], rows: bands.map((b) => ({ band: RISK_LABELS[b.band], customers: b.customers, mrr: +b.mrr.toFixed(2), revenueAtRisk: +b.revenueAtRisk.toFixed(2) })) }}
      onRowSelect={open}
    >
      <div className="flex flex-1 flex-col justify-center gap-4">
        <Donut label="Customers by leaving risk" data={bands.map((b) => ({ label: RISK_LABELS[b.band], value: b.customers, color: RISK_COLORS[b.band] }))} centerValue={formatNumber(total)} centerLabel="customers" onSelect={open} />
        <ul className="grid gap-0.5">
          {bands.map((b, index) => (
            <li key={b.band}>
              <button type="button" onClick={() => open(index)} className="-mx-2 flex w-[calc(100%+1rem)] items-center gap-2.5 rounded-md px-2 py-1 text-left hover:bg-raised">
                <span className="size-2.5 shrink-0 rounded-xs" style={{ background: RISK_COLORS[b.band] }} aria-hidden />
                <span data-legend={RISK_COLORS[b.band]}>{RISK_LABELS[b.band]} <span className="tabular text-sm text-subtle">{formatNumber(b.customers)}</span></span>
                <span className="tabular ml-auto font-semibold">{formatPercent(total ? b.customers / total : 0)}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </ChartCard>
  );
}

const GROUPS: { value: Segment["group"]; label: string }[] = [{ value: "Plan", label: "Plan" }, { value: "Value and risk", label: "Value" }, { value: "Engagement", label: "Usage" }];

export function SegmentDistribution() {
  const { overview, openList } = useDashboard();
  const [group, setGroup] = useState<Segment["group"]>("Engagement");
  const rows = overview.segments.filter((s) => s.group === group);
  const most = Math.max(1, ...rows.map((s) => s.customers));
  const open = (index: number) => openList({ title: rows[index].name, description: rows[index].rule, list: { view: "current", memberOf: rows[index].id } });
  return (
    <ChartCard
      title="Segments"
      description="Current customers in each segment"
      className="h-full"
      action={<Segmented label="Group segments by" value={group} onValueChange={setGroup} options={GROUPS} />}
      table={{ columns: ["Segment", "Customers", "Share", "Monthly revenue"], rows: rows.map((s) => [s.name, formatNumber(s.customers), formatPercent(s.share), formatCurrency(s.mrr)]) }}
      file={{
        name: "segments",
        columns: [{ key: "name", label: "Segment" }, { key: "group", label: "Group" }, { key: "rule", label: "Rule" }, { key: "customers", label: "Customers" }, { key: "share", label: "Share (%)" }, { key: "mrr", label: "Monthly revenue (INR)" }, { key: "averageLtv", label: "Average LTV (INR)" }, { key: "averageRisk", label: "Average leaving risk (%)" }, { key: "revenueAtRisk", label: "Revenue at risk (INR a month)" }],
        rows: overview.segments.map((s) => ({ name: s.name, group: s.group, rule: s.rule, customers: s.customers, share: +(s.share * 100).toFixed(2), mrr: +s.mrr.toFixed(2), averageLtv: +s.averageLtv.toFixed(2), averageRisk: +(s.averageRisk * 100).toFixed(2), revenueAtRisk: +s.revenueAtRisk.toFixed(2) })),
      }}
      onRowSelect={open}
    >
      <ul className="flex flex-1 flex-col justify-around gap-2">
        {rows.map((s, index) => {
          const color = PLAN_COLORS[s.name as Plan] ?? "var(--chart-1)";
          return (
            <li key={s.id}>
              <button type="button" onClick={() => open(index)} className="-mx-2 block w-[calc(100%+1rem)] rounded-lg px-2 py-1.5 text-left hover:bg-raised">
                <span className="flex items-baseline justify-between gap-3"><span className="font-medium">{s.name}</span><span className="tabular"><span className="font-semibold">{formatNumber(s.customers)}</span> <span className="text-sm text-subtle">{formatPercent(s.share, 0)}</span></span></span>
                <span className="mt-1.5 block h-2 rounded-full bg-raised"><span className="block h-full rounded-full" style={{ width: `${(s.customers / most) * 100}%`, background: color }} /></span>
                <span className="mt-1 block text-sm text-subtle">{s.rule}. {formatCurrency(s.mrr)} a month.</span>
              </button>
            </li>
          );
        })}
      </ul>
      {group === "Value and risk" && <p className="mt-2 text-sm text-subtle">A customer can be in both, or in neither.</p>}
    </ChartCard>
  );
}

export function LtvDistribution() {
  const { overview, openList } = useDashboard();
  const buckets = overview.ltvDistribution;
  const open = (index: number) => openList({ title: `Customers with an LTV of ${buckets[index].label}`, list: { view: "current", minLtv: buckets[index].min, maxLtv: buckets[index].max ?? undefined, sort: "ltv" } });
  return (
    <ChartCard
      title="LTV distribution"
      description="Paid so far, plus the next 12 months"
      className="h-full"
      table={{ columns: ["LTV", "Customers"], rows: buckets.map((b) => [b.label, formatNumber(b.count)]) }}
      file={{ name: "ltv-distribution", columns: [{ key: "label", label: "LTV" }, { key: "count", label: "Customers" }], rows: buckets.map((b) => ({ label: b.label, count: b.count })) }}
      onRowSelect={open}
    >
      <Bars label="Customers by lifetime value" data={buckets} series={[{ key: "count", label: "Customers", color: "var(--chart-3)" }]} format="number" height={290} onSelect={open} />
      <p className="mt-2 text-sm text-subtle">Select a bar to see its customers.</p>
    </ChartCard>
  );
}

export function CohortRetention() {
  const { overview, openList } = useDashboard();
  const cohorts = overview.cohorts;
  const months = Math.max(0, ...cohorts.map((c) => c.rates.length));
  const rates = cohorts.flatMap((c) => c.rates);
  const lowest = Math.min(...rates, 1);
  const shade = (rate: number) => `color-mix(in srgb, var(--chart-1) ${Math.round(6 + (lowest < 1 ? (rate - lowest) / (1 - lowest) : 1) * 48)}%, var(--card))`;
  const open = (index: number) => openList({ title: `Joined in ${cohorts[index].label}`, description: "Includes customers who have since left", list: { view: "joined", since: cohorts[index].start, until: cohorts[index].end, sort: "mrr" } });
  const heads = Array.from({ length: months }, (_, i) => `Month ${i + 1}`);
  return (
    <ChartCard
      title="Cohort retention"
      description="Of the customers who joined in each month, the share still with you 1, 2, 3 or more months later"
      table={{ columns: ["Joined", "Customers", ...heads], rows: cohorts.map((c) => [c.label, formatNumber(c.customers), ...heads.map((_, i) => (i < c.rates.length ? formatPercent(c.rates[i], 0) : ""))]) }}
      file={{ name: "cohort-retention", columns: [{ key: "label", label: "Joined" }, { key: "customers", label: "Customers" }, ...heads.map((h, i) => ({ key: `m${i}`, label: `${h} (%)` }))], rows: cohorts.map((c) => ({ label: c.label, customers: c.customers, ...Object.fromEntries(c.rates.map((r, i) => [`m${i}`, +(r * 100).toFixed(2)])) })) }}
      onRowSelect={open}
    >
      {!months ? <p className="py-10 text-center text-muted-foreground">Nobody who joined in the last 12 months has been with you for a whole month yet.</p> : (
        <>
          <div className="scroll-slim scroll-more relative overflow-x-auto">
            <table className="tabular w-full min-w-[46rem] border-separate border-spacing-0.5 text-sm">
              <caption className="sr-only">Share of customers still there, by month joined</caption>
              <thead className="text-subtle"><tr><th scope="col" className="sticky left-0 bg-card py-1.5 text-left font-medium">Joined</th><th scope="col" className="pr-3 text-right font-medium">Customers</th>{heads.map((h, i) => <th key={h} scope="col" className="text-center font-medium"><span className="sr-only">Month </span>{i + 1}</th>)}</tr></thead>
              <tbody>
                {cohorts.map((c, index) => (
                  <tr key={c.label}>
                    <th scope="row" className="sticky left-0 whitespace-nowrap bg-card pr-3 text-left font-normal"><button type="button" onClick={() => open(index)} className="rounded-sm text-primary-text underline-offset-4 hover:underline">{c.label}</button></th>
                    <td className="pr-3 text-right text-muted-foreground">{formatNumber(c.customers)}</td>
                    {heads.map((h, i) => i < c.rates.length
                      ? <td key={h} title={`${c.label}, month ${i + 1}: ${formatPercent(c.rates[i])} of ${formatNumber(c.customers)} still there`} className="h-8 rounded-sm text-center" style={{ background: shade(c.rates[i]) }}>{formatPercent(c.rates[i], 0)}</td>
                      : <td key={h} className="h-8" />)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-sm text-subtle">A stronger colour means more customers stayed. A month counts as 30 days, and shows once every customer in the row could have reached it.</p>
        </>
      )}
    </ChartCard>
  );
}
