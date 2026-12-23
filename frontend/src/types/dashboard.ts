import type { Customer, MetricFormat, Plan, RiskBand, Segment, SegmentId } from "@/types";

export type DashboardRange = "7d" | "30d" | "90d" | "12m" | "all" | "custom";
export type Interval = "day" | "week" | "month" | "year";
export type RiskLevel = "high" | "medium" | "low";
export type HealthBand = "healthy" | "attention" | "unhealthy";
export type Priority = "high" | "medium" | "low";
export type DashboardViewName = "admin" | "manager" | "analyst";

/** The dashboard's filters. Empty ones are left out. */
export interface DashboardFilters {
  range: DashboardRange;
  /** Only with range "custom", as YYYY-MM-DD. */
  from?: string;
  to?: string;
  interval?: Interval;
  plan?: Plan;
  segment?: SegmentId;
  risk?: RiskLevel;
  industry?: string;
  /** One of the ids in REVENUE_RANGES. */
  revenue?: string;
}

export interface TrendPoint {
  date: string;
  label: string;
  value: number;
}

export interface DashboardKpi {
  id: string;
  label: string;
  /** Null when the data can't answer it. `missing` then says why. */
  value: number | null;
  format: MetricFormat;
  note: string;
  previous: number | null;
  change: number | null;
  changeUnit: "%" | "pts";
  comparedTo: string | null;
  higherIsBetter: boolean;
  trend: TrendPoint[];
  byPlan: { label: string; value: number | null }[];
  /** Its comparison and trend come with the history. */
  needsHistory: boolean;
  missing: string | null;
}

export interface DashboardPoint {
  label: string;
  period: string;
  partial: boolean;
  start: string;
  end: string;
  customers: number;
  newCustomers: number;
  lostCustomers: number;
  mrr: number;
  newMrr: number;
  lostMrr: number;
  netMrr: number;
  churnRate: number | null;
  retention: number | null;
  revenueRetention: number | null;
  collected: number;
  recovered: number;
  paid: number;
  failed: number;
}

export type SegmentRow = Omit<Segment, "planMix" | "top"> & { revenueAtRisk: number };

export interface CohortRow {
  label: string;
  start: string;
  end: string;
  customers: number;
  /** The share still there after 1, 2, 3 ... months. Months that haven't fully passed are left out. */
  rates: number[];
}

export interface RevenueData {
  hasPayments: boolean;
  atRisk: number;
  predicted: number;
  mrr: number;
  arr: number;
  lifetime: number;
  comparison: { id: string; label: string; value: number; previous: number | null; change: number | null; higherIsBetter: boolean }[];
  forecast: {
    past: { label: string; actual: number }[];
    months: { label: string; expected: number; nobodyLeaves: number; withCampaign: number }[];
    campaignCustomers: number;
  };
}

export interface HealthData {
  average: number | null;
  bands: { band: HealthBand; customers: number; mrr: number }[];
  parts: { key: string; label: string; weight: number; help: string; score: number | null }[];
  ignoredParts: string[];
  payments: { successRate: number | null; failed: number; pastDue: number; pastDueMrr: number };
  usage: { label: string; sessions: number }[];
  usageCustomers: number;
}

export interface DashboardOverview {
  meta: {
    asOf: string;
    start: string;
    end: string;
    firstDay: string;
    days: number;
    interval: Interval;
    customers: number;
    allCustomers: number;
    churnSource: string;
    ltvSource: string;
    hasUsage: boolean;
    /** False while there is nothing but a list of customers to go by. */
    hasHealth: boolean;
    industries: string[];
  };
  kpis: DashboardKpi[];
  timeline: DashboardPoint[];
  riskBands: { band: RiskBand; customers: number; mrr: number; revenueAtRisk: number }[];
  segments: SegmentRow[];
  ltvDistribution: { label: string; count: number; min: number; max: number | null }[];
  cohorts: CohortRow[];
  revenue: RevenueData;
  health: HealthData;
}

export interface HistoryPoint {
  date: string;
  label: string;
  customers: number;
  high: number;
  medium: number;
  low: number;
  probability: number;
  revenueAtRisk: number;
  ltv: number;
  engagement: number;
  sessions: number;
  health: number;
  healthyShare: number;
}

export interface DashboardHistory {
  points: HistoryPoint[];
  kpis: Pick<DashboardKpi, "id" | "previous" | "change" | "comparedTo" | "trend">[];
  /** False when no earlier date has enough data to be scored. */
  enough: boolean;
}

export interface DashboardCustomer extends Customer {
  industry: string;
  revenueAtRisk: number;
  mainReason: string | null;
  mainReasonDetail: string;
  lastActiveDate: string | null;
  nextStep: string;
  health: number | null;
  healthBand: HealthBand | null;
}

export type DashboardSortKey = "name" | "churnProbability" | "ltv" | "mrr" | "revenueAtRisk" | "lastActiveDays" | "health";

/** Which customers to list, on top of the dashboard's filters. */
export interface CustomerList {
  view?: string;
  since?: string;
  until?: string;
  search?: string;
  memberOf?: string;
  minLtv?: number;
  maxLtv?: number;
  sort?: DashboardSortKey;
  direction?: "asc" | "desc";
  page?: number;
  pageSize?: number;
}

/** The customers, or the page, behind an insight or action. */
export interface Target {
  view: string | null;
  memberOf: string | null;
  sort: string | null;
  href: string | null;
}

export interface Insight {
  topic: string;
  title: string;
  insight: string;
  impact: string;
  action: string;
  priority: Priority;
  evidence: { label: string; value: string }[];
  target: Target;
  writtenBy: "gemini" | "rules";
}

export interface RecommendedAction {
  id: string;
  title: string;
  reason: string;
  impact: string;
  priority: Priority;
  customers: number;
  top: { id: string; name: string }[];
  target: Target;
  campaignSegment: SegmentId | null;
  writtenBy: "gemini" | "rules";
}

export interface InsightReport {
  insights: Insight[];
  actions: RecommendedAction[];
  source: "gemini" | "rules";
  generatedAt: string | null;
  /** The data or the scores changed after these were written. */
  outdated: boolean;
  aiAvailable: boolean;
  note: string | null;
}

export interface Widget {
  id: string;
  visible: boolean;
}

export interface SavedLayouts {
  activeView: DashboardViewName | null;
  layouts: Partial<Record<DashboardViewName, Widget[]>>;
}
