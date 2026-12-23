"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight, Download, Lightbulb, LoaderCircle, Megaphone, Sparkles, Users } from "lucide-react";
import { targetList, useDashboard } from "@/components/dashboard/context";
import { exportCustomers } from "@/components/dashboard/customer-table";
import { Badge, type Tone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Async, EmptyState, Skeleton } from "@/components/ui/states";
import type { Resource } from "@/hooks/use-resource";
import { formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Insight, InsightReport, Priority, RecommendedAction } from "@/types/dashboard";

const PRIORITY: Record<Priority, { label: string; tone: Tone; color: string }> = {
  high: { label: "High priority", tone: "critical", color: "var(--critical)" },
  medium: { label: "Medium priority", tone: "warning", color: "var(--warning)" },
  low: { label: "Low priority", tone: "neutral", color: "var(--border-strong)" },
};

const ORDER: Priority[] = ["high", "medium", "low"];
const time = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" });
const cardsSkeleton = <div className="grid gap-4 p-5 @3xl:grid-cols-2 @6xl:grid-cols-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-52 bg-raised" />)}</div>;

function InsightCard({ item, className }: { item: Insight; className?: string }) {
  const { openList } = useDashboard();
  const priority = PRIORITY[item.priority];
  return (
    <li className={cn("flex min-w-0 flex-col gap-3 rounded-xl border bg-background/40 p-4 transition-colors hover:border-border-strong", className)} style={{ borderTopColor: priority.color }}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Badge tone={priority.tone}>{priority.label}</Badge>
        <span className="flex items-center gap-1 text-sm text-subtle">{item.writtenBy === "gemini" ? <><Sparkles className="size-3.5" aria-hidden />Gemini</> : "Fixed rule"}</span>
      </div>
      <div>
        <h3 className="font-semibold leading-snug">{item.title}</h3>
        <p className="mt-1 text-muted-foreground">{item.insight}</p>
      </div>
      <dl className="grid gap-1 rounded-lg bg-raised/50 px-3 py-2 text-sm">
        {item.evidence.map((e) => <div key={e.label} className="flex items-baseline justify-between gap-3"><dt className="text-subtle">{e.label}</dt><dd className="tabular text-right font-medium">{e.value}</dd></div>)}
      </dl>
      <p><span className="font-medium">Impact: </span><span className="text-muted-foreground">{item.impact}</span></p>
      <p><span className="font-medium">Do next: </span><span className="text-muted-foreground">{item.action}</span></p>
      <div className="mt-auto">
        {item.target.href ? <Button asChild variant="link" size="sm"><Link href={item.target.href}>Open<ArrowRight /></Link></Button>
          : <Button variant="link" size="sm" onClick={() => openList({ title: item.title, description: "The customers behind this insight", list: targetList(item.target) })}>View customers<ArrowRight /></Button>}
      </div>
    </li>
  );
}

/** The most pressing ones first. Two rows, or two cards on a phone, until someone asks for the rest. */
function InsightCards({ insights }: { insights: Insight[] }) {
  const [all, setAll] = useState(false);
  const sorted = [...insights].sort((a, b) => ORDER.indexOf(a.priority) - ORDER.indexOf(b.priority));
  const shown = all ? sorted : sorted.slice(0, 4);
  // The last card grows, so that a row is never left half empty.
  const lastSpan = cn(shown.length % 2 === 1 && "@3xl:col-span-2", { 0: "@6xl:col-span-1", 1: "@6xl:col-span-3", 2: "@6xl:col-span-2" }[shown.length % 3]);
  return (
    <div className="p-3 @md:p-5">
      <ul className="grid gap-4 @3xl:grid-cols-2 @6xl:grid-cols-3">
        {shown.map((item, index) => <InsightCard key={item.topic} item={item} className={cn(!all && index >= 2 && "@max-3xl:hidden", index === shown.length - 1 && (!all && insights.length > 4 ? "@6xl:hidden" : lastSpan))} />)}
      </ul>
      {insights.length > 2 && <Button variant="ghost" size="sm" className={cn("mt-3", insights.length <= 4 && "@3xl:hidden")} aria-expanded={all} onClick={() => setAll((v) => !v)}>{all ? "Show fewer insights" : `Show all ${insights.length} insights`}</Button>}
    </div>
  );
}

export function InsightsPanel({ resource, generating, onGenerate }: { resource: Resource<InsightReport>; generating: boolean; onGenerate: () => void }) {
  const { canEdit } = useDashboard();
  const report = resource.data;
  const source = !report ? "What changed, why it matters and what to do next"
    : report.source === "gemini" && report.generatedAt ? `Written by Gemini on ${time.format(new Date(report.generatedAt))}, and checked against your data`
    : "Worked out from your data with fixed rules";
  return (
    <Card className="@container" style={{ backgroundImage: "linear-gradient(160deg, var(--primary-soft), transparent 32%)" }}>
      <CardHeader
        title="AI insights"
        description={source}
        action={canEdit && (
          <Button onClick={onGenerate} disabled={generating || !report?.aiAvailable}>
            {generating ? <LoaderCircle className="animate-spin" /> : <Sparkles />}{generating ? "Generating insights" : "Generate New AI Insights"}
          </Button>
        )}
      />
      {report && (report.note || report.outdated || !canEdit) && (
        <p className="mx-5 mt-3 rounded-lg bg-raised/60 px-3 py-2 text-sm text-muted-foreground" role="status">
          {[report.outdated && "Your data or scores changed after these were written. Generate new ones to update them.", report.note, !canEdit && "Your role can read insights. An admin or a member can generate new ones."].filter(Boolean).join(" ")}
        </p>
      )}
      {generating ? <div aria-busy="true"><span className="sr-only">Gemini is reading your figures</span>{cardsSkeleton}</div> : (
        <Async resource={resource} skeleton={cardsSkeleton}>
          {(data) => data.insights.length ? <InsightCards insights={data.insights} />
            : <EmptyState icon={Lightbulb} title="Nothing to point out" description="There are too few customers with these filters. Remove a filter to see insights." />}
        </Async>
      )}
    </Card>
  );
}

function ActionRow({ item, className }: { item: RecommendedAction; className?: string }) {
  const { openList, scope, canEdit } = useDashboard();
  const [exporting, setExporting] = useState(false);
  const priority = PRIORITY[item.priority];
  const list = targetList(item.target);

  async function runExport() {
    setExporting(true);
    await exportCustomers(scope, list, item.id);
    setExporting(false);
  }

  return (
    <li className={cn("grid gap-x-6 gap-y-3 px-5 py-4 @3xl:grid-cols-[minmax(0,1fr)_auto] @3xl:items-center", className)} style={{ boxShadow: `inset 3px 0 0 ${priority.color}` }}>
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1"><h3 className="font-semibold leading-snug">{item.title}</h3><Badge tone={priority.tone}>{priority.label}</Badge></div>
        <p className="mt-1 text-muted-foreground"><span className="font-medium text-foreground">Why: </span>{item.reason}</p>
        <p className="text-muted-foreground"><span className="font-medium text-foreground">Expected impact: </span>{item.impact}</p>
        {item.top.length > 0 && (
          <p className="mt-1 text-sm text-subtle">
            {item.top.map((c, i) => <span key={c.id}>{i > 0 && ", "}<Link href={`/customers/${c.id}`} className="text-primary-text underline-offset-4 hover:underline">{c.name}</Link></span>)}
            {item.customers > item.top.length && ` and ${formatNumber(item.customers - item.top.length)} more`}
          </p>
        )}
      </div>
      <div className="flex flex-wrap gap-2">
        {item.target.view && <Button size="sm" onClick={() => openList({ title: item.title, description: item.reason, list })}><Users />View {formatNumber(item.customers)}</Button>}
        {item.target.view && <Button variant="outline" size="sm" disabled={exporting} onClick={() => void runExport()}><Download />Export list</Button>}
        {canEdit && item.campaignSegment && <Button asChild variant="outline" size="sm"><Link href={`/campaigns?new=${item.campaignSegment}`}><Megaphone />Plan a campaign</Link></Button>}
      </div>
    </li>
  );
}

/** All of them on a wide screen. A phone starts with three. */
function ActionList({ actions }: { actions: RecommendedAction[] }) {
  const [all, setAll] = useState(false);
  return (
    <>
      <ul className="divide-y">{actions.map((item, index) => <ActionRow key={item.id} item={item} className={!all && index >= 3 ? "@max-3xl:hidden" : undefined} />)}</ul>
      {actions.length > 3 && <div className="border-t px-3 py-2 @3xl:hidden"><Button variant="ghost" size="sm" aria-expanded={all} onClick={() => setAll((v) => !v)}>{all ? "Show fewer actions" : `Show all ${actions.length} actions`}</Button></div>}
    </>
  );
}

export function ActionsPanel({ resource, generating }: { resource: Resource<InsightReport>; generating: boolean }) {
  return (
    <Card className="@container overflow-hidden">
      <CardHeader title="Recommended actions" description="Suggestions only. Nothing has been done, and RetainIQ doesn't contact customers by itself." className="pb-3" />
      <div className={cn("border-t transition-opacity", generating && "opacity-60")}>
        <Async resource={resource} skeleton={<div className="grid gap-3 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-20 bg-raised" />)}</div>}>
          {(data) => data.actions.length ? <ActionList actions={data.actions} />
            : <EmptyState icon={Lightbulb} title="No action needed" description="No customers with these filters need help right now." />}
        </Async>
      </div>
    </Card>
  );
}

