"use client";

import { useState } from "react";
import Link from "next/link";
import { Change } from "@/components/analytics/stat";
import { ChartCard } from "@/components/charts/chart-card";
import { Bars, Legend, LineTrend, MeterList, type Series } from "@/components/charts/charts";
import { useDashboard } from "@/components/dashboard/context";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Segmented } from "@/components/ui/tabs";
import { formatCurrency, formatNumber } from "@/lib/format";
import type { Segment } from "@/types";

const HORIZONS = [{ value: "3", label: "3 months" }, { value: "6", label: "6 months" }, { value: "12", label: "12 months" }] as const;
const FORECAST: Series[] = [
  { key: "actual", label: "So far", color: "var(--chart-1)" },
  { key: "expected", label: "Expected", color: "var(--critical)", dashed: true },
  { key: "withCampaign", label: "With a campaign", color: "var(--good)", dashed: true },
  { key: "nobodyLeaves", label: "If nobody leaves", color: "var(--subtle)", dashed: true },
];
const GROUPS: { value: Segment["group"]; label: string }[] = [{ value: "Plan", label: "Plan" }, { value: "Value and risk", label: "Value" }, { value: "Engagement", label: "Usage" }];

function Forecast() {
  const { overview } = useDashboard();
  const [horizon, setHorizon] = useState<"3" | "6" | "12">("6");
  const { past, months, campaignCustomers } = overview.revenue.forecast;
  const ahead = months.slice(0, Number(horizon));
  const now = past[past.length - 1];
  // The forecasts start where the past ends, so the lines join up.
  const points = [...past.slice(0, -1), { ...now, expected: now.actual, withCampaign: now.actual, nobodyLeaves: now.actual }, ...ahead];
  const last = ahead[ahead.length - 1];
  return (
    <ChartCard
      title="Revenue forecast"
      description="Monthly recurring revenue from the customers you have today"
      className="h-full"
      action={<Segmented label="How far ahead" value={horizon} onValueChange={setHorizon} options={HORIZONS} />}
      table={{ columns: ["Date", ...FORECAST.map((s) => s.label)], rows: points.map((p) => [p.label, ...FORECAST.map((s) => { const value = (p as Record<string, unknown>)[s.key]; return typeof value === "number" ? formatCurrency(value) : ""; })]) }}
      file={{ name: "revenue-forecast", columns: [{ key: "label", label: "Date" }, ...FORECAST.map((s) => ({ key: s.key, label: `${s.label} (INR)` }))], rows: points.map((p) => Object.fromEntries(Object.entries(p).map(([key, value]) => [key, typeof value === "number" ? +value.toFixed(2) : value]))) }}
    >
      <Legend series={FORECAST} className="mb-2" />
      <LineTrend label="Monthly recurring revenue, so far and forecast" data={points} series={FORECAST} format="currency" height={260} />
      <p className="mt-2 text-sm text-subtle">
        At today&apos;s leaving risk, {formatCurrency(Math.max(0, last.nobodyLeaves - last.expected))} of monthly revenue would be gone by {last.label}. New customers aren&apos;t included.
        {campaignCustomers > 0 && <> The campaign line assumes an offer to your {formatNumber(campaignCustomers)} high-risk customers, after costs. <Link href="/simulator" className="text-primary-text underline-offset-4 hover:underline">Change the assumptions</Link></>}
      </p>
    </ChartCard>
  );
}

function Comparison() {
  const { overview } = useDashboard();
  const { comparison, hasPayments } = overview.revenue;
  return (
    <Card className="flex h-full flex-col">
      <CardHeader title="Compared with the period before" description={`This period is ${formatNumber(overview.meta.days)} days long. Each pair of bars has its own scale.`} />
      <ul className="flex flex-1 flex-col justify-around gap-4 p-5">
        {comparison.map((row) => {
          const noPayments = !hasPayments && (row.id === "collected" || row.id === "recovered");
          const most = Math.max(row.value, row.previous ?? 0) || 1;
          return (
            <li key={row.id}>
              <div className="flex flex-wrap items-baseline justify-between gap-x-3"><span>{row.label}</span><span className="tabular font-semibold">{noPayments ? "None" : formatCurrency(row.value)}</span></div>
              {noPayments ? <p className="text-sm text-subtle">Import a payments file to see this.</p> : (
                <>
                  <div className="mt-1.5 h-2 rounded-full bg-raised"><div className="h-full rounded-full bg-chart-1" style={{ width: `${(row.value / most) * 100}%` }} /></div>
                  {row.previous !== null && <div className="mt-1 h-2 rounded-full bg-raised"><div className="h-full rounded-full bg-border-strong" style={{ width: `${(row.previous / most) * 100}%` }} /></div>}
                  <div className="mt-1">
                    {row.change !== null ? <Change value={row.change} higherIsBetter={row.higherIsBetter} label={`from ${formatCurrency(row.previous!)}`} />
                      : <p className="text-sm text-subtle">{row.previous === null ? "Not enough history to compare" : `${formatCurrency(row.previous)} in the period before`}</p>}
                  </div>
                </>
              )}
            </li>
          );
        })}
      </ul>
      <Legend series={[{ label: "This period", color: "var(--chart-1)" }, { label: "Period before", color: "var(--border-strong)" }]} className="px-5 pb-4" />
    </Card>
  );
}

function Collected() {
  const { overview } = useDashboard();
  const points = overview.timeline.map((p) => ({ ...p, firstTry: p.collected - p.recovered }));
  const series: Series[] = [{ key: "firstTry", label: "Paid first time", color: "var(--chart-2)" }, { key: "recovered", label: "Recovered after a failed payment", color: "var(--good)" }];
  return (
    <ChartCard
      title="Revenue collected"
      description="Payments received in each period"
      className="h-full"
      table={{ columns: ["Period", "Collected", "Recovered"], rows: points.map((p) => [p.period, formatCurrency(p.collected), formatCurrency(p.recovered)]) }}
      file={{ name: "revenue-collected", columns: [{ key: "start", label: "From" }, { key: "end", label: "To" }, { key: "collected", label: "Collected (INR)" }, { key: "recovered", label: "Recovered (INR)" }, { key: "failed", label: "Failed payments" }], rows: points.map((p) => ({ start: p.start, end: p.end, collected: +p.collected.toFixed(2), recovered: +p.recovered.toFixed(2), failed: p.failed })) }}
    >
      {overview.revenue.hasPayments ? <><Legend series={series} className="mb-2" /><Bars label="Revenue collected in each period" data={points} series={series} format="currency" tooltipKey="period" stacked zoom height={240} /></>
        : <p className="grid min-h-60 place-items-center text-center text-muted-foreground">Import a payments file to see what was collected.</p>}
    </ChartCard>
  );
}

function BySegment() {
  const { overview, openList } = useDashboard();
  const [group, setGroup] = useState<Segment["group"]>("Plan");
  const rows = overview.segments.filter((s) => s.group === group);
  return (
    <ChartCard
      title="Revenue by segment"
      description="Monthly revenue, and how much of it is at risk"
      className="h-full"
      action={<Segmented label="Group revenue by" value={group} onValueChange={setGroup} options={GROUPS} />}
      table={{ columns: ["Segment", "Monthly revenue", "At risk"], rows: rows.map((s) => [s.name, formatCurrency(s.mrr), formatCurrency(s.revenueAtRisk)]) }}
      file={{ name: "revenue-by-segment", columns: [{ key: "name", label: "Segment" }, { key: "mrr", label: "Monthly revenue (INR)" }, { key: "revenueAtRisk", label: "Revenue at risk (INR a month)" }], rows: rows.map((s) => ({ name: s.name, mrr: +s.mrr.toFixed(2), revenueAtRisk: +s.revenueAtRisk.toFixed(2) })) }}
      onRowSelect={(index) => openList({ title: rows[index].name, description: rows[index].rule, list: { view: "current", memberOf: rows[index].id, sort: "mrr" } })}
    >
      <div className="flex flex-1 flex-col justify-around gap-4">
        <MeterList rows={rows.map((s) => ({ label: s.name, value: s.mrr, display: formatCurrency(s.mrr), detail: `${formatCurrency(s.revenueAtRisk)} at risk` }))} />
        <div className="flex flex-wrap gap-2">
          {rows.map((s) => <Button key={s.id} variant="outline" size="sm" onClick={() => openList({ title: s.name, description: s.rule, list: { view: "current", memberOf: s.id, sort: "mrr" } })}>View {s.name}</Button>)}
        </div>
      </div>
    </ChartCard>
  );
}

export function RevenuePanel() {
  const { overview } = useDashboard();
  const { revenue } = overview;
  const by = Object.fromEntries(revenue.comparison.map((row) => [row.id, row.value]));
  const figures = [
    { label: "Total revenue", value: revenue.hasPayments ? formatCurrency(revenue.lifetime) : "None", note: revenue.hasPayments ? "Paid so far, all time" : "No payments imported" },
    { label: "Predicted", value: formatCurrency(revenue.predicted), note: "Next 12 months" },
    { label: "At risk", value: formatCurrency(revenue.atRisk), note: "A month, by leaving risk" },
    { label: "MRR", value: formatCurrency(revenue.mrr), note: "A month" },
    { label: "ARR", value: formatCurrency(revenue.arr), note: "MRR times 12" },
    { label: "Lost", value: formatCurrency(by.lost ?? 0), note: "Monthly revenue, this period" },
    { label: "Recovered", value: revenue.hasPayments ? formatCurrency(by.recovered ?? 0) : "None", note: revenue.hasPayments ? "After failed payments, this period" : "No payments imported" },
  ];
  return (
    <section aria-labelledby="revenue-title" className="@container grid gap-4">
      <Card className="overflow-hidden" style={{ backgroundImage: "linear-gradient(120deg, color-mix(in srgb, var(--chart-2) 9%, transparent), transparent 45%)" }}>
        <h2 id="revenue-title" className="px-5 pb-3 pt-4 text-[1.0625rem] font-semibold">Revenue intelligence</h2>
        <dl className="-ml-px grid grid-cols-2 border-t @2xl:grid-cols-4 @5xl:grid-cols-7">
          {figures.map((f) => (
            <div key={f.label} className="min-w-0 border-b border-l px-4 py-3 -mb-px">
              <dt className="text-muted-foreground">{f.label}</dt>
              <dd><span className="text-xl font-semibold">{f.value}</span><span className="block text-sm text-subtle">{f.note}</span></dd>
            </div>
          ))}
        </dl>
      </Card>
      <div className="grid gap-4 @4xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]"><Forecast /><Comparison /></div>
      <div className="grid gap-4 @4xl:grid-cols-2"><Collected /><BySegment /></div>
    </section>
  );
}
