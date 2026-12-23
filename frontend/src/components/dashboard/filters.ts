import { usePathname, useSearchParams } from "next/navigation";
import { useMemo } from "react";
import { REVENUE_RANGES } from "@/services/dashboard";
import type { Plan, SegmentId } from "@/types";
import type { DashboardFilters, DashboardRange, Interval, RiskLevel } from "@/types/dashboard";

export const RANGE_OPTIONS: { value: DashboardRange; label: string }[] = [
  { value: "7d", label: "Last 7 days" }, { value: "30d", label: "Last 30 days" }, { value: "90d", label: "Last 90 days" },
  { value: "12m", label: "Last 12 months" }, { value: "all", label: "All time" }, { value: "custom", label: "Custom dates" },
];
export const INTERVAL_OPTIONS: { value: Interval | "auto"; label: string }[] = [
  { value: "auto", label: "Automatic" }, { value: "day", label: "Daily" }, { value: "week", label: "Weekly" }, { value: "month", label: "Monthly" }, { value: "year", label: "Yearly" },
];
export const PLAN_OPTIONS: { value: Plan | "all"; label: string }[] = [
  { value: "all", label: "All plans" }, { value: "Premium", label: "Premium" }, { value: "Business", label: "Business" }, { value: "Free", label: "Free" },
];
/** Plans have a filter of their own, so they aren't repeated here. */
export const SEGMENT_OPTIONS: { value: SegmentId | "all"; label: string }[] = [
  { value: "all", label: "All segments" }, { value: "high-value", label: "High value" }, { value: "at-risk", label: "At risk" },
  { value: "power-users", label: "Power users" }, { value: "steady", label: "Steady" }, { value: "drifting", label: "Drifting" }, { value: "dormant", label: "Dormant" },
];
export const RISK_OPTIONS: { value: RiskLevel | "all"; label: string }[] = [
  { value: "all", label: "All risk levels" }, { value: "high", label: "High risk" }, { value: "medium", label: "Medium risk" }, { value: "low", label: "Low risk" },
];

export const DEFAULT_RANGE: DashboardRange = "90d";
/** The filters that choose customers. The dates and the interval aren't among them. */
const CUSTOMER_FILTERS = ["plan", "segment", "risk", "industry", "revenue"] as const;

/** Links can be mistyped or out of date, so an unknown value is left out instead of causing an error. */
const known = <T extends string>(value: string | null, options: readonly { value: T | "all" }[]) => (value !== "all" && options.some((o) => o.value === value) ? (value as T) : undefined);

function readDay(value: string | null) {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return undefined;
  const day = new Date(`${value}T00:00:00Z`);
  return Number.isNaN(day.getTime()) || day.toISOString().slice(0, 10) !== value ? undefined : value;
}

function parse(params: URLSearchParams): DashboardFilters {
  const from = readDay(params.get("from"));
  const to = readDay(params.get("to"));
  // "all" is a real choice here, not the absence of one.
  let range = RANGE_OPTIONS.find((o) => o.value === params.get("range"))?.value ?? DEFAULT_RANGE;
  if (range === "custom" && !(from && to && from <= to)) range = DEFAULT_RANGE;
  const interval = params.get("interval");
  return {
    range,
    ...(range === "custom" ? { from, to } : {}),
    interval: interval === "auto" ? undefined : (known(interval, INTERVAL_OPTIONS) as Interval | undefined),
    plan: known(params.get("plan"), PLAN_OPTIONS),
    segment: known(params.get("segment"), SEGMENT_OPTIONS),
    risk: known(params.get("risk"), RISK_OPTIONS),
    industry: params.get("industry")?.slice(0, 80) || undefined,
    revenue: REVENUE_RANGES.find((r) => r.id === params.get("revenue"))?.id,
  };
}

export const hasCustomerFilters = (filters: DashboardFilters) => CUSTOMER_FILTERS.some((key) => filters[key]);

/** Filters live in the URL, so links, refresh and the back button all keep them. */
export function useDashboardFilters() {
  const params = useSearchParams();
  const pathname = usePathname();
  const text = params.toString();
  const filters = useMemo(() => parse(new URLSearchParams(text)), [text]);

  function update(changes: Partial<Record<keyof DashboardFilters, string>>) {
    const next = new URLSearchParams(window.location.search);
    for (const [key, value] of Object.entries(changes)) {
      if (!value || value === "all" && key !== "range") next.delete(key);
      else next.set(key, value);
    }
    if (next.get("range") === DEFAULT_RANGE) next.delete("range");
    if (next.get("range") !== "custom") {
      next.delete("from");
      next.delete("to");
    }
    if (next.get("interval") === "auto") next.delete("interval");
    window.history.replaceState(null, "", next.size ? `${pathname}?${next}` : pathname);
  }

  const clear = () => update({ range: DEFAULT_RANGE, interval: "auto", ...Object.fromEntries(CUSTOMER_FILTERS.map((key) => [key, "all"])) });
  return { filters, update, clear };
}
