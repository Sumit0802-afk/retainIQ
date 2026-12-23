"use client";

import { useState, type ReactNode } from "react";
import { ChartCard, type ChartFile } from "@/components/charts/chart-card";
import { Bars, Legend, LineTrend, ZOOM_FROM, type Series } from "@/components/charts/charts";
import { useDashboard } from "@/components/dashboard/context";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/states";
import { Segmented } from "@/components/ui/tabs";
import { formatDate, formatMetric } from "@/lib/format";
import type { MetricFormat } from "@/types";
import type { DashboardPoint } from "@/types/dashboard";

const HEIGHT = 250;
const INTERVAL_WORDS = { day: "Daily", week: "Weekly", month: "Monthly", year: "Yearly" };

interface Measure {
  key: keyof DashboardPoint;
  label: string;
  format: MetricFormat;
}

/** Percentages are exported as 2.6 and not 0.026, to match the column names. */
export const exportValue = (value: number | null, format: MetricFormat) => (value === null ? "" : format === "percent" ? +(value * 100).toFixed(2) : +value.toFixed(2));
export const exportLabel = (label: string, format: MetricFormat) => `${label}${format === "percent" ? " (%)" : format === "currency" ? " (INR)" : ""}`;

function timelineFile(name: string, points: DashboardPoint[], measures: Measure[]): ChartFile {
  return {
    name,
    columns: [{ key: "start", label: "From" }, { key: "end", label: "To" }, ...measures.map((m) => ({ key: m.key, label: exportLabel(m.label, m.format) }))],
    rows: points.map((p) => ({ start: p.start, end: p.end, ...Object.fromEntries(measures.map((m) => [m.key, exportValue(p[m.key] as number | null, m.format)])) })),
  };
}

const dayBefore = (iso: string, days: number) => {
  const day = new Date(`${iso}T00:00:00Z`);
  day.setUTCDate(day.getUTCDate() - days);
  return day.toISOString().slice(0, 10);
};

interface TimelineCardProps {
  name: string;
  title: string;
  description: string;
  measures: Measure[];
  onSelect: (point: DashboardPoint) => void;
  action?: ReactNode;
  children: (points: DashboardPoint[], select: (index: number) => void, height: number) => ReactNode;
}

function TimelineCard({ name, title, description, measures, onSelect, action, children }: TimelineCardProps) {
  const { overview } = useDashboard();
  const points = overview.timeline;
  const select = (index: number) => onSelect(points[index]);
  const short = points.length > 1 ? [points[0].partial && "first", points[points.length - 1].partial && "last"].filter(Boolean) : [];
  const note = [
    "Select a point to see its customers.",
    points.length >= ZOOM_FROM && "Drag the ends of the strip to zoom in.",
    short.length > 0 && `The ${short.join(" and ")} ${short.length > 1 ? "periods are" : "period is"} shorter than the rest.`,
  ].filter(Boolean).join(" ");
  return (
    <ChartCard
      title={title}
      description={`${INTERVAL_WORDS[overview.meta.interval]}. ${description}`}
      className="h-full"
      action={action}
      table={{ columns: ["Period", ...measures.map((m) => m.label)], rows: points.map((p) => [p.partial ? `${p.period} (partial)` : p.period, ...measures.map((m) => (p[m.key] === null ? "None" : formatMetric(p[m.key] as number, m.format)))]) }}
      file={timelineFile(name, points, measures)}
      onRowSelect={select}
    >
      {children(points, select, HEIGHT)}
      <p className="mt-2 text-sm text-subtle">{note}</p>
    </ChartCard>
  );
}

/** The rates look back 30 days from the end of each period, so their lists do too. */
function useLeftInMonth(title: string) {
  const { openList } = useDashboard();
  return (point: DashboardPoint) => openList({ title, description: `The 30 days up to ${formatDate(point.end)}`, list: { view: "left", since: dayBefore(point.end, 29), until: point.end, sort: "mrr" } });
}

export function ChurnTrend() {
  const open = useLeftInMonth("Customers who left");
  const measures: Measure[] = [{ key: "churnRate", label: "Leaving rate", format: "percent" }, { key: "lostCustomers", label: "Customers who left", format: "number" }];
  return (
    <TimelineCard name="churn-trend" title="Churn trend" description="Share of customers who left, over the 30 days before each point" measures={measures} onSelect={open}>
      {(points, select, height) => <LineTrend label="Monthly leaving rate over time" data={points} series={[{ key: "churnRate", label: "Leaving rate", color: "var(--critical)" }]} format="percent" tooltipKey="period" fill fromZero zoom onSelect={select} height={height} />}
    </TimelineCard>
  );
}

const RETENTION: Series[] = [{ key: "retention", label: "Customers kept", color: "var(--chart-1)" }, { key: "revenueRetention", label: "Revenue kept", color: "var(--chart-2)" }];

export function RetentionTrend() {
  const open = useLeftInMonth("Customers who left");
  return (
    <TimelineCard name="retention-trend" title="Retention trend" description="Share still there after the 30 days before each point" measures={[{ key: "retention", label: "Customers kept", format: "percent" }, { key: "revenueRetention", label: "Revenue kept", format: "percent" }]} onSelect={open}>
      {(points, select, height) => <><Legend series={RETENTION} className="mb-2" /><LineTrend label="Customers and revenue kept over time" data={points} series={RETENTION} format="percent" tooltipKey="period" zoom onSelect={select} height={height - 26} /></>}
    </TimelineCard>
  );
}

function useJoinedOrLeft() {
  const { openList } = useDashboard();
  return (point: DashboardPoint) => openList({ title: "New and lost customers", description: point.period, joinedOrLeft: true, list: { view: "joined", since: point.start, until: point.end, sort: "mrr" } });
}

const GROWTH: Series[] = [{ key: "newMrr", label: "Gained", color: "var(--chart-2)" }, { key: "lostMrr", label: "Lost", color: "var(--critical)" }];

export function RevenueGrowth() {
  const open = useJoinedOrLeft();
  const measures: Measure[] = [{ key: "newMrr", label: "Gained", format: "currency" }, { key: "lostMrr", label: "Lost", format: "currency" }, { key: "netMrr", label: "Net change", format: "currency" }];
  return (
    <TimelineCard name="revenue-growth" title="Revenue growth" description="Monthly revenue gained from new customers, and lost with those who left" measures={measures} onSelect={open}>
      {(points, select, height) => <><Legend series={GROWTH} className="mb-2" /><Bars label="Monthly revenue gained and lost" data={points} series={GROWTH} format="currency" tooltipKey="period" zoom onSelect={select} height={height - 26} /></>}
    </TimelineCard>
  );
}

export function MrrTrend() {
  const open = useJoinedOrLeft();
  return (
    <TimelineCard name="mrr-trend" title="MRR trend" description="Monthly recurring revenue at the end of each period" measures={[{ key: "mrr", label: "Monthly recurring revenue", format: "currency" }, { key: "customers", label: "Customers", format: "number" }]} onSelect={open}>
      {(points, select, height) => <LineTrend label="Monthly recurring revenue over time" data={points} series={[{ key: "mrr", label: "MRR", color: "var(--chart-1)" }]} format="currency" tooltipKey="period" zoom onSelect={select} height={height} />}
    </TimelineCard>
  );
}

const MOVES: Series[] = [{ key: "newCustomers", label: "New", color: "var(--chart-1)" }, { key: "lostCustomers", label: "Lost", color: "var(--critical)" }];

export function NewVsLost() {
  const open = useJoinedOrLeft();
  const measures: Measure[] = [{ key: "newCustomers", label: "New", format: "number" }, { key: "lostCustomers", label: "Lost", format: "number" }, { key: "customers", label: "Total at the end", format: "number" }];
  return (
    <TimelineCard name="new-vs-lost" title="New and lost customers" description="Customers who joined and customers who left" measures={measures} onSelect={open}>
      {(points, select, height) => <><Legend series={MOVES} className="mb-2" /><Bars label="New and lost customers" data={points} series={MOVES} format="number" tooltipKey="period" zoom onSelect={select} height={height - 26} /></>}
    </TimelineCard>
  );
}

const RISK_MEASURES = {
  revenueAtRisk: { label: "Revenue at risk", format: "currency", color: "var(--critical)" },
  probability: { label: "Predicted churn", format: "percent", color: "var(--serious)" },
  high: { label: "High-risk customers", format: "number", color: "var(--chart-1)" },
} as const;
type RiskMeasure = keyof typeof RISK_MEASURES;
const RISK_CHOICES = [{ value: "revenueAtRisk", label: "Revenue" }, { value: "probability", label: "Churn" }, { value: "high", label: "Customers" }] as const;

/** A chart of earlier scores: its loading, failed and not-enough-data states in one place. */
export function HistoryBody({ height, children }: { height: number; children: ReactNode }) {
  const { history } = useDashboard();
  const box = (content: ReactNode) => <div className="grid place-items-center rounded-lg bg-raised/50 px-6 text-center" style={{ height }}>{content}</div>;
  if (history.error) return box(<div><p className="text-muted-foreground">Earlier scores didn&apos;t load. {history.error.message}</p><Button variant="outline" size="sm" className="mt-3" onClick={history.refresh}>Try again</Button></div>);
  if (!history.data) return <div aria-busy="true"><span className="sr-only">Loading earlier scores</span><div style={{ height }}><Skeleton className="h-full bg-raised" /></div></div>;
  if (!history.data.enough) return box(<p className="max-w-sm text-muted-foreground">There isn&apos;t enough history to compare scores in this period. A score needs about two months of data before it.</p>);
  return <div className={history.refreshing ? "opacity-60 transition-opacity" : "transition-opacity"}>{children}</div>;
}

export function RevenueAtRiskTrend() {
  const { history, openList } = useDashboard();
  const [measure, setMeasure] = useState<RiskMeasure>("revenueAtRisk");
  const points = history.data?.points ?? [];
  const chosen = RISK_MEASURES[measure];
  const measures = Object.entries(RISK_MEASURES) as [RiskMeasure, (typeof RISK_MEASURES)[RiskMeasure]][];
  return (
    <ChartCard
      title="Revenue at risk over time"
      description="Each customer's leaving risk times their monthly revenue"
      className="h-full"
      action={<Segmented label="Measure" value={measure} onValueChange={setMeasure} options={RISK_CHOICES} />}
      table={{ columns: ["Date", ...measures.map(([, m]) => m.label)], rows: points.map((p) => [formatDate(p.date), ...measures.map(([key, m]) => formatMetric(p[key], m.format))]) }}
      file={{ name: "revenue-at-risk", columns: [{ key: "date", label: "Date" }, ...measures.map(([key, m]) => ({ key, label: exportLabel(m.label, m.format) }))], rows: points.map((p) => ({ date: p.date, ...Object.fromEntries(measures.map(([key, m]) => [key, exportValue(p[key], m.format)])) })) }}
    >
      <HistoryBody height={HEIGHT}>
        <LineTrend label={`${chosen.label} over time`} data={points} series={[{ key: measure, label: chosen.label, color: chosen.color }]} format={chosen.format} fill fromZero zoom height={HEIGHT} onSelect={() => openList({ title: "Customers with the most revenue at risk", description: "As of today. Lists for earlier dates aren't kept.", list: { view: "current", sort: "revenueAtRisk" } })} />
      </HistoryBody>
      <p className="mt-2 text-sm text-subtle">Earlier dates use the data known at the time, scored with today&apos;s model.</p>
    </ChartCard>
  );
}
