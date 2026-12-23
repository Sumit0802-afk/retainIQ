"use client";

import { createContext, useContext } from "react";
import type { Resource } from "@/hooks/use-resource";
import type { CustomerList, DashboardFilters, DashboardHistory, DashboardOverview, Target } from "@/types/dashboard";

export interface OpenList {
  title: string;
  description?: string;
  list: CustomerList;
  /** Lets someone switch between the customers who joined and who left. */
  joinedOrLeft?: boolean;
}

interface DashboardContextValue {
  filters: DashboardFilters;
  /** The filters without the interval, for data that doesn't depend on it. */
  scope: Omit<DashboardFilters, "interval">;
  overview: DashboardOverview;
  history: Resource<DashboardHistory>;
  /** False for viewers, who can look but not change anything. */
  canEdit: boolean;
  openList: (list: OpenList) => void;
}

const DashboardContext = createContext<DashboardContextValue | null>(null);
export const DashboardProvider = DashboardContext.Provider;

export function useDashboard() {
  const value = useContext(DashboardContext);
  if (!value) throw new Error("useDashboard must be used inside the dashboard.");
  return value;
}

/** The list behind an insight or action. */
export const targetList = (target: Target): CustomerList => ({
  view: target.view ?? "current", memberOf: target.memberOf ?? undefined, sort: (target.sort as CustomerList["sort"]) ?? undefined,
});
