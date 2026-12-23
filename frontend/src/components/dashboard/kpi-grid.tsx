"use client";

import { useState } from "react";
import Link from "next/link";
import { Activity, BadgeCheck, CalendarRange, ChartSpline, CircleAlert, Gem, HeartHandshake, IndianRupee, ShieldCheck, TrendingDown, TriangleAlert, Users, type LucideIcon } from "lucide-react";
import { Change } from "@/components/analytics/stat";
import { LineTrend, MeterList, Sparkline } from "@/components/charts/charts";
import { PLAN_COLORS } from "@/components/charts/colors";
import { useDashboard } from "@/components/dashboard/context";
import { CustomerTable } from "@/components/dashboard/customer-table";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/states";
import { formatMetric } from "@/lib/format";
import type { Plan } from "@/types";
import type { CustomerList, DashboardHistory, DashboardKpi } from "@/types/dashboard";

interface KpiStyle {
  icon: LucideIcon;
  color: string;
  /** The customers behind the figure. */
  list?: CustomerList;
  page?: { href: string; label: string };
}

const KPIS: Record<string, KpiStyle> = {
  customers: { icon: Users, color: "var(--chart-1)", list: { view: "current", sort: "mrr" }, page: { href: "/customers", label: "Open Customers" } },
  active: { icon: Activity, color: "var(--chart-2)", list: { view: "active", sort: "lastActiveDays", direction: "asc" }, page: { href: "/segments", label: "Open Segments" } },
  "high-risk": { icon: TriangleAlert, color: "var(--critical)", list: { view: "high-risk" }, page: { href: "/churn", label: "Open Churn Analytics" } },
  "medium-risk": { icon: CircleAlert, color: "var(--warning)", list: { view: "medium-risk" }, page: { href: "/churn", label: "Open Churn Analytics" } },
  "low-risk": { icon: ShieldCheck, color: "var(--good)", list: { view: "low-risk" }, page: { href: "/churn", label: "Open Churn Analytics" } },
  "predicted-churn": { icon: TrendingDown, color: "var(--serious)", list: { view: "current" }, page: { href: "/churn", label: "Open Churn Analytics" } },
  "revenue-at-risk": { icon: IndianRupee, color: "var(--critical)", list: { view: "current", sort: "revenueAtRisk" }, page: { href: "/simulator", label: "Open Simulator" } },
  ltv: { icon: Gem, color: "var(--mauve)", list: { view: "current", sort: "ltv" }, page: { href: "/ltv", label: "Open LTV Analytics" } },
  retention: { icon: HeartHandshake, color: "var(--good)", list: { view: "left", sort: "mrr" }, page: { href: "/churn", label: "Open Churn Analytics" } },
  mrr: { icon: ChartSpline, color: "var(--chart-1)", list: { view: "current", sort: "mrr" }, page: { href: "/reports", label: "Open Reports" } },
  arr: { icon: CalendarRange, color: "var(--chart-2)", list: { view: "current", sort: "mrr" }, page: { href: "/reports", label: "Open Reports" } },
  saved: { icon: BadgeCheck, color: "var(--good)", page: { href: "/campaigns", label: "Open Campaigns" } },
};

/** The card with the comparison and trend that come from earlier scores. */
function withHistory(kpi: DashboardKpi, history: DashboardHistory | undefined): DashboardKpi {
  const past = kpi.needsHistory ? history?.kpis.find((k) => k.id === kpi.id) : undefined;
  return past ? { ...kpi, ...past } : kpi;
}

function Comparison({ kpi, waiting }: { kpi: DashboardKpi; waiting: boolean }) {
  if (waiting) return <><Skeleton className="mt-1 h-3.5 w-28 rounded bg-raised" /><span className="sr-only">Loading the comparison</span></>;
  if (kpi.change !== null && kpi.comparedTo) return <Change value={kpi.change} unit={kpi.changeUnit} higherIsBetter={kpi.higherIsBetter} label={`vs ${kpi.comparedTo}`} />;
  // From zero, a percentage means nothing, so the earlier figure is shown as it was.
  if (kpi.previous !== null && kpi.comparedTo) return <p className="text-sm text-subtle">{formatMetric(kpi.previous, kpi.format)} on {kpi.comparedTo}</p>;
  return <p className="text-sm text-subtle">Not enough history to compare</p>;
}

function KpiCard({ kpi, waiting, onOpen }: { kpi: DashboardKpi; waiting: boolean; onOpen: () => void }) {
  const { icon: Icon, color } = KPIS[kpi.id] ?? KPIS.customers;
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-label={`${kpi.label}: ${kpi.value === null ? kpi.missing : formatMetric(kpi.value, kpi.format)}. Open details`}
      style={{ backgroundImage: `linear-gradient(150deg, color-mix(in srgb, ${color} 11%, transparent), transparent 55%)` }}
      className="group flex min-w-0 flex-col justify-between overflow-hidden rounded-xl border bg-card text-left transition-[transform,border-color,box-shadow] duration-200 hover:-translate-y-0.5 hover:border-border-strong hover:shadow-float"
    >
      <span className="block w-full px-4 pt-3.5">
        <span className="flex items-start justify-between gap-2">
          <span className="leading-snug text-muted-foreground">{kpi.label}</span>
          <span className="hidden size-8 shrink-0 place-items-center rounded-lg transition-transform group-hover:scale-105 @md:grid" style={{ color, background: `color-mix(in srgb, ${color} 15%, transparent)` }}><Icon className="size-4" aria-hidden /></span>
        </span>
        {kpi.value === null ? (
          <><span className="mt-1 block text-[1.75rem] font-semibold leading-tight text-subtle">None</span><span className="block text-sm text-subtle">{kpi.missing}</span></>
        ) : (
          <><span className="mt-1 block text-[1.75rem] font-semibold leading-tight">{formatMetric(kpi.value, kpi.format)}</span><Comparison kpi={kpi} waiting={waiting} /></>
        )}
      </span>
      {waiting ? <span className="block h-12" /> : kpi.trend.length > 1 ? <Sparkline values={kpi.trend.map((p) => p.value)} color={color} className="mt-2.5" /> : <span className="block h-4" />}
    </button>
  );
}

function KpiDetails({ kpi, waiting }: { kpi: DashboardKpi; waiting: boolean }) {
  const { scope, canEdit } = useDashboard();
  const { color, list, page } = KPIS[kpi.id] ?? KPIS.customers;
  const plans = kpi.byPlan.filter((p): p is { label: string; value: number } => p.value !== null);
  return (
    <div className="scroll-slim min-h-0 flex-1 overflow-y-auto">
      <div className="grid gap-x-8 gap-y-5 p-5 md:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className="min-w-0">
          <p className="text-[2.25rem] font-semibold leading-none">{kpi.value === null ? "None" : formatMetric(kpi.value, kpi.format)}</p>
          <div className="mt-2">{kpi.value === null ? <p className="text-subtle">{kpi.missing}</p> : <Comparison kpi={kpi} waiting={waiting} />}</div>
          <p className="mt-3 max-w-[60ch] text-muted-foreground">{kpi.note}</p>
          {kpi.previous !== null && kpi.value !== null && (
            <dl className="mt-3 flex flex-wrap gap-x-8 gap-y-1 text-sm">
              <div><dt className="text-subtle">Now</dt><dd className="tabular font-semibold">{formatMetric(kpi.value, kpi.format)}</dd></div>
              <div><dt className="text-subtle">{kpi.comparedTo?.startsWith("the") ? "Period before" : kpi.comparedTo}</dt><dd className="tabular font-semibold">{formatMetric(kpi.previous, kpi.format)}</dd></div>
            </dl>
          )}
          {page && <Button asChild variant="link" className="mt-3"><Link href={page.href}>{page.label}</Link></Button>}
        </div>
        {kpi.value !== null && plans.length > 0 && (
          <div>
            <h3 className="mb-3 font-semibold">By plan</h3>
            <MeterList rows={plans.map((p) => ({ label: p.label, value: p.value, display: formatMetric(p.value, kpi.format), color: PLAN_COLORS[p.label as Plan] }))} />
          </div>
        )}
        {kpi.trend.length > 1 && (
          <div className="min-w-0 md:col-span-2">
            <h3 className="mb-2 font-semibold">Trend</h3>
            <LineTrend label={`${kpi.label} over time`} data={kpi.trend} series={[{ key: "value", label: kpi.label, color }]} format={kpi.format} height={200} />
            {kpi.needsHistory && <p className="mt-2 text-sm text-subtle">Earlier dates are scored from the data known at the time, with the model you use today.</p>}
          </div>
        )}
      </div>
      {list && kpi.value !== null && (
        <div className="border-t pt-4">
          <h3 className="px-5 pb-3 font-semibold">{kpi.id === "retention" ? "Customers who left in this period" : "Customers"}</h3>
          <CustomerTable filters={scope} list={list} name={kpi.id} canEdit={canEdit} pageSize={5} />
        </div>
      )}
    </div>
  );
}

export function KpiGrid() {
  const { overview, history } = useDashboard();
  const [openId, setOpenId] = useState<string | null>(null);
  const past = history.refreshing ? undefined : history.data;
  const kpis = overview.kpis.map((kpi) => withHistory(kpi, past));
  const isWaiting = (kpi: DashboardKpi) => kpi.needsHistory && !past && !history.error;
  const open = kpis.find((kpi) => kpi.id === openId);
  return (
    <section aria-label="Key figures" className="@container">
      <div className="grid grid-cols-2 gap-3 sm:gap-4 @2xl:grid-cols-3 @4xl:grid-cols-4 @7xl:grid-cols-6">
        {kpis.map((kpi) => <KpiCard key={kpi.id} kpi={kpi} waiting={isWaiting(kpi)} onOpen={() => setOpenId(kpi.id)} />)}
      </div>
      <Dialog open={Boolean(open)} onOpenChange={(next) => !next && setOpenId(null)} title={open?.label ?? "Details"} className="max-w-5xl">
        {open && <KpiDetails kpi={open} waiting={isWaiting(open)} />}
      </Dialog>
    </section>
  );
}
