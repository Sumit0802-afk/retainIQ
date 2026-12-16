import type { Plan, RiskBand } from "@/types";

/** A plan or risk level keeps its colour on every page. */
export const PLAN_COLORS: Record<Plan, string> = { Premium: "var(--chart-1)", Business: "var(--chart-2)", Free: "var(--chart-3)" };
export const RISK_COLORS: Record<RiskBand, string> = { low: "var(--good)", medium: "var(--warning)", high: "var(--serious)", critical: "var(--critical)" };
