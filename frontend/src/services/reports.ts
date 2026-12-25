import type { DateRange, Report, ReportId } from "@/types";
import { RANGE_LABELS, RISK_LABELS } from "@/lib/labels";
import { formatCurrency, formatNumber, formatPercent } from "@/lib/format";
import { sum } from "@/lib/utils";
import * as metrics from "@/mocks/metrics";
import { request } from "./client";

const round = (value: number, digits = 0) => +value.toFixed(digits);

function build(id: ReportId, range: DateRange): Report {
  const period = `${RANGE_LABELS[range]}, to 15 Dec 2026`;
  const timeline = metrics.timeline(range);

  if (id === "analytics") {
    const segments = metrics.segments();
    const [customers, churn, revenue, ltv] = metrics.dashboard(range).kpis;
    return {
      id, name: "Analytics overview", description: "Customers, revenue and risk for every segment.", period,
      summary: [
        { label: "Customers", value: formatNumber(customers.value) },
        { label: "Monthly revenue", value: formatCurrency(revenue.value) },
        { label: "Monthly leaving rate", value: formatPercent(churn.value) },
        { label: "Average LTV", value: formatCurrency(ltv.value) },
      ],
      chartTitle: "Customers over time", chartFormat: "number",
      chart: timeline.map((p) => ({ label: p.label, value: p.customers })),
      columns: [
        { key: "segment", label: "Segment", numeric: false }, { key: "customers", label: "Customers", numeric: true },
        { key: "mrr", label: "Monthly revenue (INR)", numeric: true }, { key: "ltv", label: "Average LTV (INR)", numeric: true },
        { key: "engagement", label: "Engagement", numeric: true }, { key: "risk", label: "Average risk (%)", numeric: true },
      ],
      rows: segments.map((s) => ({ segment: s.name, customers: s.customers, mrr: s.mrr, ltv: round(s.averageLtv), engagement: round(s.averageEngagement), risk: round(s.averageRisk * 100, 1) })),
    };
  }

  if (id === "churn") {
    const churn = metrics.churn(range);
    return {
      id, name: "Leaving risk report", description: "Cancellations in the period and who is at risk now.", period,
      summary: [
        { label: "Monthly leaving rate", value: formatPercent(churn.churnRate) },
        { label: "Cancelled", value: formatNumber(churn.churned) },
        { label: "Monthly revenue lost", value: formatCurrency(churn.mrrLost) },
        { label: "At risk now", value: formatNumber(churn.atRiskCustomers) },
      ],
      chartTitle: "Cancellations per interval", chartFormat: "number",
      chart: timeline.map((p) => ({ label: p.label, value: p.churned })),
      columns: [
        { key: "id", label: "Customer ID", numeric: false }, { key: "name", label: "Customer", numeric: false }, { key: "plan", label: "Plan", numeric: false },
        { key: "risk", label: "Leaving risk (%)", numeric: true }, { key: "band", label: "Risk level", numeric: false }, { key: "mrr", label: "Monthly revenue (INR)", numeric: true },
        { key: "factor", label: "Main factor", numeric: false },
      ],
      rows: churn.highRisk.map((c) => ({ id: c.id, name: c.name, plan: c.plan, risk: round(c.churnProbability * 100), band: RISK_LABELS[c.riskBand], mrr: c.mrr, factor: c.riskDrivers[0].label })),
    };
  }

  if (id === "ltv") {
    const ltv = metrics.ltv();
    return {
      id, name: "LTV report", description: "Revenue to date and expected revenue for your top 50 customers.", period: "As of 15 Dec 2026",
      summary: [
        { label: "Average LTV", value: formatCurrency(ltv.averageLtv) },
        { label: "Paid to date", value: formatCurrency(ltv.averageToDate) },
        { label: "Next 12 months", value: formatCurrency(ltv.averagePredicted) },
        { label: "Total expected", value: formatCurrency(ltv.totalPredicted) },
      ],
      chartTitle: "Paying customers by LTV", chartFormat: "number",
      chart: ltv.distribution.map((b) => ({ label: b.label, value: b.count })),
      columns: [
        { key: "id", label: "Customer ID", numeric: false }, { key: "name", label: "Customer", numeric: false }, { key: "plan", label: "Plan", numeric: false },
        { key: "toDate", label: "Revenue to date (INR)", numeric: true }, { key: "predicted", label: "Next 12 months (INR)", numeric: true }, { key: "ltv", label: "LTV (INR)", numeric: true },
      ],
      rows: ltv.top.map((c) => ({ id: c.id, name: c.name, plan: c.plan, toDate: c.revenueToDate, predicted: c.predictedLtv, ltv: c.ltv })),
    };
  }

  const last = timeline[timeline.length - 1];
  return {
    id, name: "Revenue report", description: "Monthly recurring revenue and customer movement.", period,
    summary: [
      { label: "Monthly revenue", value: formatCurrency(last.mrr) },
      { label: "Annualised", value: formatCurrency(last.mrr * 12) },
      { label: "New customers", value: formatNumber(sum(timeline, (p) => p.newCustomers)) },
      { label: "Cancelled", value: formatNumber(sum(timeline, (p) => p.churned)) },
    ],
    chartTitle: "Monthly recurring revenue", chartFormat: "currency",
    chart: timeline.map((p) => ({ label: p.label, value: p.mrr })),
    columns: [
      { key: "period", label: "Period", numeric: false }, { key: "mrr", label: "Monthly revenue (INR)", numeric: true }, { key: "customers", label: "Customers", numeric: true },
      { key: "added", label: "New", numeric: true }, { key: "lost", label: "Cancelled", numeric: true }, { key: "churn", label: "Monthly leaving rate (%)", numeric: true },
    ],
    rows: timeline.map((p) => ({ period: p.period, mrr: p.mrr, customers: p.customers, added: p.newCustomers, lost: p.churned, churn: round(p.churnRate * 100, 1) })).reverse(),
  };
}

export const getReport = ({ id, range }: { id: ReportId; range: DateRange }) =>
  request<Report>({ path: `/reports/${id}?range=${range}`, mock: () => build(id, range) });

/** Adds the download to the company's audit log. A failure doesn't take the file away from the person. */
export const noteExport = (report: Report, format: "csv" | "json") =>
  request<void>({ path: `/reports/${report.id}/exported`, method: "POST", body: { format, rows: report.rows.length }, mock: () => undefined }).catch(() => undefined);
