"use client";

import { useState } from "react";
import { CalendarDays, ChartNoAxesColumn, ListFilter, X } from "lucide-react";
import { hasCustomerFilters, INTERVAL_OPTIONS, PLAN_OPTIONS, RANGE_OPTIONS, RISK_OPTIONS, SEGMENT_OPTIONS, type useDashboardFilters } from "@/components/dashboard/filters";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogBody, DialogFooter } from "@/components/ui/dialog";
import { Field, Input } from "@/components/ui/form";
import { Select } from "@/components/ui/select";
import { formatDate, formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";
import { REVENUE_RANGES } from "@/services/dashboard";
import type { DashboardFilters, DashboardOverview } from "@/types/dashboard";

const REVENUE_OPTIONS = [{ value: "all", label: "Any revenue" }, ...REVENUE_RANGES.map((r) => ({ value: r.id, label: r.id === "free" ? r.label : `${r.label} a month` }))];

function CustomDates({ first, last, from, to, onApply, onClose }: { first?: string; last?: string; from?: string; to?: string; onApply: (from: string, to: string) => void; onClose: () => void }) {
  const [start, setStart] = useState(from ?? "");
  const [end, setEnd] = useState(to ?? last ?? "");
  const problem = !start || !end ? undefined : start > end ? "The first day must not be after the last day." : last && start > last ? `Your newest data is from ${formatDate(last)}.` : undefined;
  return (
    <form className="contents" onSubmit={(event) => { event.preventDefault(); if (start && end && !problem) onApply(start, end); }}>
      <DialogBody className="grid gap-4 sm:grid-cols-2">
        <Field label="First day" error={problem} hint={first && `Your data starts on ${formatDate(first)}.`}><Input type="date" required value={start} max={last} onChange={(event) => setStart(event.target.value)} /></Field>
        <Field label="Last day"><Input type="date" required value={end} max={last} onChange={(event) => setEnd(event.target.value)} /></Field>
      </DialogBody>
      <DialogFooter><Button variant="ghost" onClick={onClose}>Cancel</Button><Button type="submit" disabled={!start || !end || Boolean(problem)}>Show these dates</Button></DialogFooter>
    </form>
  );
}

interface FilterBarProps extends ReturnType<typeof useDashboardFilters> {
  meta?: DashboardOverview["meta"];
}

/** What the chosen filters mean for the page, in words. */
function describe(filters: DashboardFilters, meta: DashboardOverview["meta"]) {
  const customers = hasCustomerFilters(filters) ? `${formatNumber(meta.customers)} of ${formatNumber(meta.allCustomers)} current customers` : `${formatNumber(meta.customers)} current customers`;
  return `${formatDate(meta.start)} to ${formatDate(meta.end)}. ${customers}.`;
}

/** One row of filters that every widget follows. Phones show the dates, and the rest behind a button. */
export function FilterBar({ filters, update, clear, meta }: FilterBarProps) {
  const [choosing, setChoosing] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const industries = meta?.industries ?? [];
  const industryOptions = [{ value: "all", label: "All industries" }, ...[...new Set([...industries, ...(filters.industry ? [filters.industry] : [])])].map((name) => ({ value: name, label: name }))];
  const changed = hasCustomerFilters(filters) || filters.range !== "90d" || Boolean(filters.interval);
  const inUse = [filters.interval, filters.segment, filters.plan, filters.risk, filters.industry, filters.revenue].filter(Boolean).length;
  const notes = [
    meta && describe(filters, meta),
    (filters.risk || filters.segment) && "Risk and segment go by each customer's latest score, so they also change the figures for earlier dates.",
    filters.interval && meta && filters.interval !== meta.interval && `These dates are too long for a ${filters.interval === "day" ? "daily" : "weekly"} chart, so it shows ${meta.interval}s.`,
    filters.interval === "year" && meta && meta.days < 400 && "Choose All time to compare years.",
  ].filter(Boolean).join(" ");

  return (
    <Card aria-label="Filters" className="p-3 sm:p-4" data-print="hide">
      <div className="grid grid-cols-2 gap-2 @2xl:flex @2xl:flex-wrap @2xl:items-center">
        <div className="col-span-2 flex gap-2 @2xl:contents">
          <Select aria-label="Date range" className="flex-1 @2xl:flex-none" icon={CalendarDays} value={filters.range} onValueChange={(range) => (range === "custom" ? setChoosing(true) : update({ range }))} options={RANGE_OPTIONS} />
          <Button variant="outline" aria-expanded={expanded} className="@2xl:hidden" onClick={() => setExpanded((v) => !v)}><ListFilter />{expanded ? "Hide filters" : inUse ? `Filters (${inUse})` : "Filters"}</Button>
        </div>
        {filters.range === "custom" && <Button variant="outline" onClick={() => setChoosing(true)}>Change dates</Button>}
        <div className={cn("contents", !expanded && "@max-2xl:hidden")}>
          <Select aria-label="Show charts by" icon={ChartNoAxesColumn} value={filters.interval ?? "auto"} onValueChange={(interval) => update({ interval })} options={INTERVAL_OPTIONS} />
          <Select aria-label="Segment" value={filters.segment ?? "all"} onValueChange={(segment) => update({ segment })} options={SEGMENT_OPTIONS} />
          <Select aria-label="Plan" value={filters.plan ?? "all"} onValueChange={(plan) => update({ plan })} options={PLAN_OPTIONS} />
          <Select aria-label="Risk level" value={filters.risk ?? "all"} onValueChange={(risk) => update({ risk })} options={RISK_OPTIONS} />
          {industryOptions.length > 1
            ? <Select aria-label="Industry" value={filters.industry ?? "all"} onValueChange={(industry) => update({ industry })} options={industryOptions} />
            : <Button variant="outline" disabled className="justify-start text-subtle" title="Your customers have no industry. Add an Industry column to your customers file.">No industries</Button>}
          <Select aria-label="Revenue range" value={filters.revenue ?? "all"} onValueChange={(revenue) => update({ revenue })} options={REVENUE_OPTIONS} />
        </div>
        {changed && <Button variant="ghost" onClick={clear}><X />Clear filters</Button>}
      </div>
      <p className="mt-2.5 min-h-5 text-sm text-subtle" aria-live="polite">{notes}</p>
      <Dialog open={choosing} onOpenChange={setChoosing} title="Choose dates" description="Both days are included.">
        <CustomDates first={meta?.firstDay} last={meta?.asOf} from={filters.from} to={filters.to} onClose={() => setChoosing(false)} onApply={(from, to) => { update({ range: "custom", from, to }); setChoosing(false); }} />
      </Dialog>
    </Card>
  );
}
