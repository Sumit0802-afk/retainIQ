"use client";

import { useState } from "react";
import Link from "next/link";
import { HeartPulse } from "lucide-react";
import { ChartCard } from "@/components/charts/chart-card";
import { Bars, Legend, LineTrend, type Series } from "@/components/charts/charts";
import { useDashboard } from "@/components/dashboard/context";
import { HEALTH } from "@/components/dashboard/health-bands";
import { HistoryBody } from "@/components/dashboard/trend-charts";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/states";
import { Segmented } from "@/components/ui/tabs";
import { formatCurrency, formatDate, formatNumber, formatPercent } from "@/lib/format";
import { sum } from "@/lib/utils";

const SCORES = {
  health: { label: "Average health", color: "var(--good)" },
  engagement: { label: "Average engagement", color: "var(--chart-1)" },
} as const;
const PAYMENTS: Series[] = [{ key: "paid", label: "Paid", color: "var(--chart-2)" }, { key: "failed", label: "Failed", color: "var(--critical)" }];

function Score() {
  const { overview, openList } = useDashboard();
  const { average, bands, parts, ignoredParts } = overview.health;
  const total = sum(bands, (b) => b.customers);
  return (
    <Card className="@container" style={{ backgroundImage: "linear-gradient(120deg, color-mix(in srgb, var(--good) 8%, transparent), transparent 40%)" }}>
      <CardHeader title="Customer health" description="How well things are going right now, from 0 to 100. Leaving risk is separate: it predicts the future." />
      <div className="grid gap-6 p-5 @4xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <div>
          <p className="flex items-baseline gap-2"><span className="text-[2.75rem] font-semibold leading-none">{average === null ? "None" : Math.round(average)}</span><span className="text-subtle">average score</span></p>
          {total > 0 && (
            <div className="mt-4 flex h-3 gap-0.5 overflow-hidden rounded-full" role="img" aria-label={bands.map((b) => `${HEALTH[b.band].label} ${formatPercent(b.customers / total)}`).join(", ")}>
              {bands.map((b) => b.customers > 0 && <span key={b.band} style={{ width: `${(b.customers / total) * 100}%`, background: HEALTH[b.band].color }} />)}
            </div>
          )}
          <ul className="mt-3 grid gap-0.5">
            {bands.map((b) => (
              <li key={b.band}>
                <button type="button" onClick={() => openList({ title: `${HEALTH[b.band].label} customers`, description: `Health score ${HEALTH[b.band].range.toLowerCase()}`, list: { view: b.band, sort: "health", direction: "asc" } })} className="-mx-2 flex w-[calc(100%+1rem)] items-center gap-2.5 rounded-md px-2 py-1.5 text-left hover:bg-raised">
                  <span className="size-2.5 shrink-0 rounded-xs" style={{ background: HEALTH[b.band].color }} aria-hidden />
                  <span>{HEALTH[b.band].label} <span className="text-sm text-subtle">{HEALTH[b.band].range}</span></span>
                  <span className="tabular ml-auto text-right"><span className="font-semibold">{formatNumber(b.customers)}</span> <span className="text-sm text-subtle">{formatPercent(total ? b.customers / total : 0)}</span></span>
                </button>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3 className="font-semibold">What makes up the score</h3>
          <ul className="mt-3 grid gap-3">
            {parts.map((p) => (
              <li key={p.key}>
                <div className="flex items-baseline justify-between gap-3"><span>{p.label} <span className="text-sm text-subtle">{formatPercent(p.weight, 0)} of the score</span></span><span className="tabular font-semibold">{p.score === null ? "None" : `${Math.round(p.score)} of 100`}</span></div>
                <div className="mt-1 h-2 rounded-full bg-raised"><div className="h-full rounded-full bg-chart-1" style={{ width: `${p.score ?? 0}%` }} /></div>
                <p className="mt-1 text-sm text-subtle">{p.help}</p>
              </li>
            ))}
          </ul>
          {ignoredParts.length > 0 && <p className="mt-3 rounded-lg bg-raised/60 px-3 py-2 text-sm text-muted-foreground">Left out until you import a usage file: {ignoredParts.join(", ").toLowerCase()}.</p>}
        </div>
      </div>
    </Card>
  );
}

function ScoreTrend() {
  const { history } = useDashboard();
  const [measure, setMeasure] = useState<keyof typeof SCORES>("health");
  const points = history.data?.points ?? [];
  const { label, color } = SCORES[measure];
  return (
    <ChartCard
      title="Score trend"
      description="Average score of the customers you had on each date"
      className="h-full"
      action={<Segmented label="Score" value={measure} onValueChange={setMeasure} options={[{ value: "health", label: "Health" }, { value: "engagement", label: "Engagement" }]} />}
      table={{ columns: ["Date", "Health", "Engagement", "Healthy"], rows: points.map((p) => [formatDate(p.date), p.health.toFixed(1), p.engagement.toFixed(1), formatPercent(p.healthyShare)]) }}
      file={{ name: "health-trend", columns: [{ key: "date", label: "Date" }, { key: "health", label: "Average health" }, { key: "engagement", label: "Average engagement" }, { key: "healthyShare", label: "Healthy (%)" }], rows: points.map((p) => ({ date: p.date, health: +p.health.toFixed(1), engagement: +p.engagement.toFixed(1), healthyShare: +(p.healthyShare * 100).toFixed(2) })) }}
    >
      <HistoryBody height={210}><LineTrend label={`${label} over time`} data={points} series={[{ key: measure, label, color }]} format="number" zoom height={210} /></HistoryBody>
    </ChartCard>
  );
}

function Usage() {
  const { overview, openList } = useDashboard();
  const { usage, usageCustomers } = overview.health;
  return (
    <ChartCard
      title="Usage trend"
      description={`Sessions a week for each customer, over ${usage.length || 12} weeks`}
      className="h-full"
      table={{ columns: ["Week to", "Sessions a customer"], rows: usage.map((w) => [w.label, w.sessions.toFixed(1)]) }}
      file={{ name: "usage-trend", columns: [{ key: "label", label: "Week to" }, { key: "sessions", label: "Sessions a customer" }], rows: usage.map((w) => ({ label: w.label, sessions: +w.sessions.toFixed(2) })) }}
    >
      {usage.length ? (
        <>
          <LineTrend label="Weekly sessions for each customer" data={usage} series={[{ key: "sessions", label: "Sessions", color: "var(--chart-2)" }]} format="decimal" fill fromZero height={210} onSelect={() => openList({ title: "Customers with falling usage", description: "Sessions fell by more than 40% in a month", list: { view: "falling-usage", sort: "revenueAtRisk" } })} />
          <p className="mt-2 text-sm text-subtle">{formatNumber(usageCustomers)} customers who were with you for the whole time. Always the latest weeks, whatever dates you choose.</p>
        </>
      ) : <p className="grid min-h-52 place-items-center text-center text-muted-foreground">{overview.meta.hasUsage ? "No customer has been with you for 12 weeks yet." : "Import a usage file to see this."}</p>}
    </ChartCard>
  );
}

function Payments() {
  const { overview, openList } = useDashboard();
  const { payments } = overview.health;
  const points = overview.timeline;
  return (
    <ChartCard
      title="Payment behaviour"
      description={payments.successRate === null ? "No payments in this period" : `${formatPercent(payments.successRate)} of payment attempts succeeded in this period`}
      className="h-full"
      table={{ columns: ["Period", "Paid", "Failed"], rows: points.map((p) => [p.period, formatNumber(p.paid), formatNumber(p.failed)]) }}
      file={{ name: "payments", columns: [{ key: "start", label: "From" }, { key: "end", label: "To" }, { key: "paid", label: "Paid" }, { key: "failed", label: "Failed" }], rows: points.map((p) => ({ start: p.start, end: p.end, paid: p.paid, failed: p.failed })) }}
    >
      {overview.revenue.hasPayments ? (
        <>
          <Legend series={PAYMENTS} className="mb-2" />
          <Bars label="Payment attempts that were paid and that failed" data={points} series={PAYMENTS} format="number" tooltipKey="period" stacked height={184} onSelect={() => openList({ title: "Customers with failed payments", description: "At least one in the last 90 days", list: { view: "failed-payments", sort: "mrr" } })} />
          <p className="mt-2 text-sm text-subtle">{formatNumber(payments.pastDue)} {payments.pastDue === 1 ? "customer is" : "customers are"} past due now, worth {formatCurrency(payments.pastDueMrr)} a month.</p>
        </>
      ) : <p className="grid min-h-52 place-items-center text-center text-muted-foreground">Import a payments file to see this.</p>}
    </ChartCard>
  );
}

export function HealthPanel() {
  const { overview } = useDashboard();
  if (!overview.meta.hasHealth) {
    return (
      <Card>
        <CardHeader title="Customer health" />
        <EmptyState icon={HeartPulse} title="Health needs more than a list of customers" description="Import usage, payments or support tickets, and every customer gets a health score." action={<Button asChild><Link href="/import">Import data</Link></Button>} />
      </Card>
    );
  }
  return (
    <section aria-label="Customer health" className="@container grid gap-4">
      <Score />
      <div className="grid gap-4 @3xl:grid-cols-2 @6xl:grid-cols-3"><ScoreTrend /><Usage /><div className="@3xl:col-span-2 @6xl:col-span-1"><Payments /></div></div>
    </section>
  );
}
