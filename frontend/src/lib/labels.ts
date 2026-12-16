import type { CampaignStatus, CustomerStatus, DateRange, RiskBand } from "@/types";

export const RANGE_LABELS: Record<DateRange, string> = {
  "7d": "Last 7 days",
  "30d": "Last 30 days",
  "90d": "Last 90 days",
  "12m": "Last 12 months",
};

export const RISK_LABELS: Record<RiskBand, string> = {
  low: "Low", medium: "Medium", high: "High", critical: "Critical",
};

export const RISK_RANGES: Record<RiskBand, string> = {
  low: "Under 15%", medium: "15 to 35%", high: "35 to 60%", critical: "60% and over",
};

export const STATUS_LABELS: Record<CustomerStatus, string> = {
  active: "Active", past_due: "Past due", cancelled: "Cancelled",
};

export const CAMPAIGN_STATUS_LABELS: Record<CampaignStatus, string> = {
  draft: "Draft", scheduled: "Scheduled", active: "Active", paused: "Paused", completed: "Completed",
};
