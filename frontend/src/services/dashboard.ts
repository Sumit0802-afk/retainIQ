import type { Paginated } from "@/types";
import type { CustomerList, DashboardCustomer, DashboardFilters, DashboardHistory, DashboardOverview, DashboardViewName, InsightReport, SavedLayouts, Widget } from "@/types/dashboard";
import { request } from "./client";

/** Sample mode shows the simpler dashboard in dashboard-view.tsx, which never calls these. */
const noSample = (): never => {
  throw new Error("This dashboard needs the API. Set NEXT_PUBLIC_DATA_SOURCE to api.");
};

/** Ranges of monthly revenue: from `min`, and below `max`. */
export const REVENUE_RANGES: { id: string; label: string; min?: number; max?: number }[] = [
  { id: "free", label: "Pays nothing", max: 1 },
  { id: "under-1k", label: "Under ₹1,000", min: 1, max: 1000 },
  { id: "1k-5k", label: "₹1,000 to ₹4,999", min: 1000, max: 5000 },
  { id: "5k-10k", label: "₹5,000 to ₹9,999", min: 5000, max: 10_000 },
  { id: "over-10k", label: "₹10,000 or more", min: 10_000 },
];

function toParams({ revenue, interval, ...filters }: DashboardFilters, extra: Record<string, string | number | undefined> = {}) {
  const range = REVENUE_RANGES.find((r) => r.id === revenue);
  const values = { ...filters, interval, min_revenue: range?.min, max_revenue: range?.max, ...extra };
  return new URLSearchParams(Object.entries(values).filter(([, v]) => v !== undefined && v !== "").map(([k, v]) => [k, String(v)])).toString();
}

export const getOverview = (filters: DashboardFilters) => request<DashboardOverview>({ path: `/dashboard/overview?${toParams(filters)}`, mock: noSample });

/** Scores on earlier dates. The interval doesn't change them, so it isn't sent and they aren't loaded again. */
export const getHistory = (filters: Omit<DashboardFilters, "interval">) => request<DashboardHistory>({ path: `/dashboard/history?${toParams(filters)}`, mock: noSample });

const listParams = ({ memberOf, minLtv, maxLtv, pageSize, ...list }: CustomerList) => ({ ...list, member_of: memberOf, min_ltv: minLtv, max_ltv: maxLtv, page_size: pageSize });

export const getDashboardCustomers = ({ filters, list }: { filters: DashboardFilters; list: CustomerList }) =>
  request<Paginated<DashboardCustomer>>({ path: `/dashboard/customers?${toParams(filters, listParams(list))}`, mock: noSample });

export const exportDashboardCustomers = (filters: DashboardFilters, list: CustomerList) =>
  request<DashboardCustomer[]>({ path: `/dashboard/customers/export?${toParams(filters, listParams({ ...list, page: undefined, pageSize: undefined }))}`, mock: noSample });

export const getInsights = (filters: Omit<DashboardFilters, "interval">) => request<InsightReport>({ path: `/dashboard/insights?${toParams(filters)}`, mock: noSample });
export const generateInsights = (filters: Omit<DashboardFilters, "interval">) => request<InsightReport>({ path: `/dashboard/insights?${toParams(filters)}`, method: "POST", mock: noSample });

export const getLayouts = () => request<SavedLayouts>({ path: "/dashboard/layout", mock: noSample });
export const saveLayout = (view: DashboardViewName, widgets?: Widget[]) => request<SavedLayouts>({ path: "/dashboard/layout", method: "PATCH", body: { view, widgets }, mock: noSample });
export const resetLayout = (view: DashboardViewName) => request<void>({ path: `/dashboard/layout/${view}`, method: "DELETE", mock: noSample });
