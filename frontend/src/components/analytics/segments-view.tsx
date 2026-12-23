"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { PLAN_COLORS } from "@/components/charts/colors";
import { RiskBadge } from "@/components/customers/badges";
import { CustomerCell } from "@/components/customers/customer-cell";
import { PageHeader } from "@/components/layout/page-header";
import { DataTable, type Column } from "@/components/tables/data-table";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Async } from "@/components/ui/states";
import { useResource } from "@/hooks/use-resource";
import { formatCurrency, formatNumber, formatPercent } from "@/lib/format";
import { cn } from "@/lib/utils";
import { getSegments } from "@/services/analytics";
import type { Customer, Plan, Segment } from "@/types";

const GROUPS: Segment["group"][] = ["Plan", "Value and risk", "Engagement"];

const columns: Column<Customer>[] = [
  { key: "name", header: "Customer", mobile: "title", cell: (c) => <CustomerCell customer={c} /> },
  { key: "engagement", header: "Engagement", numeric: true, cell: (c) => c.engagement },
  { key: "risk", header: "Leaving risk", cell: (c) => <RiskBadge customer={c} /> },
  { key: "ltv", header: "LTV", numeric: true, cell: (c) => formatCurrency(c.ltv) },
];

function customersLink(segment: Segment) {
  return segment.group === "Plan" ? `/customers?plan=${segment.name}&status=current` : `/customers?segment=${segment.id}`;
}

function SegmentDetail({ segment }: { segment: Segment }) {
  const facts: [string, string][] = [
    ["Monthly revenue", formatCurrency(segment.mrr)],
    ["Average LTV", formatCurrency(segment.averageLtv)],
    ["Average engagement", `${segment.averageEngagement.toFixed(0)}/100`],
    ["Average leaving risk", formatPercent(segment.averageRisk, 0)],
  ];
  return (
    <Card aria-live="polite" className="lg:sticky lg:top-[5.25rem]">
      <div className="flex flex-wrap items-start justify-between gap-3 px-5 pt-4">
        <div>
          <h2 className="text-xl font-semibold leading-snug">{segment.name}</h2>
          <p className="text-muted-foreground">{segment.rule}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button asChild variant="outline"><Link href={customersLink(segment)}>View customers</Link></Button>
          <Button asChild><Link href={`/campaigns?new=${segment.id}`}>Create campaign</Link></Button>
        </div>
      </div>
      <p className="px-5 pt-4"><span className="text-[2.25rem] font-semibold leading-none">{formatNumber(segment.customers)}</span> <span className="text-muted-foreground">customers, {formatPercent(segment.share, 0)} of the total</span></p>
      <dl className="mx-5 mt-4 grid grid-cols-2 gap-x-6 border-t sm:grid-cols-4">
        {facts.map(([label, value]) => <div key={label} className="py-3"><dt className="text-sm text-subtle">{label}</dt><dd className="tabular text-lg font-semibold">{value}</dd></div>)}
      </dl>
      {segment.group !== "Plan" && (
        <div className="mx-5 border-t py-4">
          <p className="mb-2 text-sm text-subtle">Plan mix</p>
          <div className="flex h-3 gap-0.5 overflow-hidden rounded-md" aria-hidden>
            {(Object.keys(PLAN_COLORS) as Plan[]).map((p) => <div key={p} style={{ width: `${segment.planMix[p] * 100}%`, background: PLAN_COLORS[p] }} />)}
          </div>
          <ul className="mt-2 flex flex-wrap gap-x-5 gap-y-1">
            {(Object.keys(PLAN_COLORS) as Plan[]).map((p) => <li key={p} className="flex items-center gap-1.5"><span className="size-2.5 rounded-xs" style={{ background: PLAN_COLORS[p] }} aria-hidden />{p} <span className="tabular font-semibold">{formatPercent(segment.planMix[p], 0)}</span></li>)}
          </ul>
        </div>
      )}
      <div className="border-t">
        <CardHeader title="Highest-value customers" className="pb-1" />
        <DataTable caption={`Highest-value customers in ${segment.name}`} columns={columns} rows={segment.top} rowKey={(c) => c.id} dense empty={null} />
      </div>
    </Card>
  );
}

function SegmentsContent({ segments }: { segments: Segment[] }) {
  const params = useSearchParams();
  const pathname = usePathname();
  const selected = segments.find((s) => s.id === params.get("segment")) ?? segments.find((s) => s.id === "at-risk") ?? segments[0];
  return (
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <div className="grid gap-4">
        {GROUPS.map((group) => (
          <Card key={group}>
            <CardHeader title={group} description={group === "Value and risk" ? "These can overlap" : "Every customer is in exactly one"} />
            <ul className="p-2 pt-2.5">
              {segments.filter((s) => s.group === group).map((s) => (
                <li key={s.id}>
                  <button type="button" aria-pressed={s.id === selected.id} onClick={() => window.history.replaceState(null, "", `${pathname}?segment=${s.id}`)} className={cn("w-full rounded-lg px-3 py-2.5 text-left transition-colors hover:bg-raised/60 focus-visible:outline-offset-[-2px]", s.id === selected.id && "bg-primary-soft hover:bg-primary-soft")}>
                    <span className="flex items-baseline justify-between gap-3">
                      <span className="font-medium">{s.name}</span>
                      <span className="tabular"><span className="font-semibold">{formatNumber(s.customers)}</span> <span className="inline-block w-10 text-right text-sm text-subtle">{formatPercent(s.share, 0)}</span></span>
                    </span>
                    <span className="mt-1.5 block h-1.5 rounded-full bg-raised"><span className="block h-full rounded-full bg-primary" style={{ width: `${s.share * 100}%` }} /></span>
                  </button>
                </li>
              ))}
            </ul>
          </Card>
        ))}
      </div>
      <SegmentDetail segment={selected} />
    </div>
  );
}

export function SegmentsView() {
  const resource = useResource(getSegments, undefined);
  return (
    <>
      <PageHeader title="Segmentation" description="Compare groups of current customers, then open one or plan a campaign for it." />
      <Async resource={resource}>{(segments) => <SegmentsContent segments={segments} />}</Async>
    </>
  );
}
