import type { AssistantReply, Customer } from "@/types";
import { RISK_LABELS } from "@/lib/labels";
import { formatCurrency, formatDate, formatNumber, formatPercent } from "@/lib/format";
import { campaigns } from "./campaigns";
import { currentCustomers, customers } from "./customers";
import { churn, dashboard, ltv, segments } from "./metrics";

const riskTable = (rows: Customer[]) => ({
  columns: ["Customer", "Risk", "LTV"],
  rows: rows.map((c) => [c.name, formatPercent(c.churnProbability, 0), formatCurrency(c.ltv)]),
});

/**
 * Keyword-matched sample answers. Every figure is read from the sample dataset.
 * This stands in for the Gemini summary endpoint described in docs/architecture.md.
 */
export function answer(question: string): AssistantReply {
  const q = question.toLowerCase();
  const has = (...words: string[]) => words.some((word) => q.includes(word));

  const person = customers.find((c) => q.includes(c.name.toLowerCase()));
  if (person) {
    if (person.cancelledDate) {
      return { text: `${person.name} at ${person.company} cancelled on ${formatDate(person.cancelledDate)}. They paid ${formatCurrency(person.revenueToDate)} in total.`, links: [{ label: "Open customer", href: `/customers/${person.id}` }] };
    }
    const [first, second] = person.riskDrivers;
    return {
      text: `${person.name} at ${person.company} has a leaving risk of ${formatPercent(person.churnProbability, 0)} (${RISK_LABELS[person.riskBand].toLowerCase()}). The biggest factor is ${first.label.toLowerCase()}${second && second.label !== "Base rate" ? `, then ${second.label.toLowerCase()}` : ""}. Their LTV is ${formatCurrency(person.ltv)}.`,
      links: [{ label: "Open customer", href: `/customers/${person.id}` }],
    };
  }

  if (has("campaign", "offer", "win back", "win-back")) {
    if (has("create", "new", "start", "launch", "make", "draft")) {
      const risk = churn("30d");
      return {
        text: `I would start with the at-risk segment: ${formatNumber(risk.atRiskCustomers)} customers paying ${formatCurrency(risk.atRiskMrr)} a month. Keep 10% as a holdout so you can measure the effect. The form opens with that segment filled in.`,
        links: [{ label: "Create campaign", href: "/campaigns?new=at-risk" }],
      };
    }
    const measured = campaigns.filter((c) => c.results && c.holdoutPercent > 0);
    const lift = (c: (typeof measured)[number]) => c.results!.treatedRetention - c.results!.holdoutRetention;
    const ranked = [...measured].sort((a, b) => lift(b) - lift(a));
    return {
      text: `${ranked[0].name} did best against its holdout group. Retention was ${(lift(ranked[0]) * 100).toFixed(0)} points higher for customers you contacted.`,
      table: { columns: ["Campaign", "Lift", "Retained"], rows: ranked.slice(0, 4).map((c) => [c.name, `${(lift(c) * 100).toFixed(0)} pts`, formatNumber(c.results!.retained)]) },
      links: [{ label: "View campaigns", href: "/campaigns" }],
    };
  }

  if (has("why", "reason", "cause", "driver")) {
    const risk = churn("30d");
    const [first, second, third] = risk.drivers;
    return {
      text: `Among the ${formatNumber(risk.atRiskCustomers)} customers at risk, ${first.label.toLowerCase()} adds the most to the score, followed by ${second.label.toLowerCase()} and ${third.label.toLowerCase()}. These are factors in the score, not proven causes.`,
      table: { columns: ["Factor", "Customers", "Avg. points"], rows: risk.drivers.map((d) => [d.label, formatNumber(d.customers), (d.averagePoints * 100).toFixed(0)]) },
      links: [{ label: "Open leaving risk", href: "/churn" }],
    };
  }

  if (has("ltv", "lifetime", "forecast", "value")) {
    const value = ltv();
    return {
      text: `Average LTV is ${formatCurrency(value.averageLtv)}: ${formatCurrency(value.averageToDate)} paid so far and ${formatCurrency(value.averagePredicted)} expected over the next 12 months. The top 10% of paying customers hold ${formatPercent(value.tiers[0].share, 0)} of the total.`,
      links: [{ label: "Open LTV analytics", href: "/ltv" }],
    };
  }

  if (has("risk", "churn", "leaving", "cancel")) {
    const risk = churn("30d");
    return {
      text: `${formatNumber(risk.atRiskCustomers)} customers have a leaving risk of 35% or more. Together they pay ${formatCurrency(risk.atRiskMrr)} a month. These five are the most likely to leave.`,
      table: riskTable(risk.highRisk.slice(0, 5)),
      links: [{ label: "View at-risk customers", href: "/customers?segment=at-risk" }],
    };
  }

  if (has("revenue", "mrr", "money", "save")) {
    const data = dashboard("30d");
    return {
      text: `Monthly revenue is ${formatCurrency(data.kpis[2].value)}, a change of ${formatPercent(data.kpis[2].change)} over 30 days. A campaign with the default assumptions would keep about ${formatCurrency(data.revenueImpact.result.netSaved)} over 12 months after costs.`,
      links: [{ label: "Open revenue simulator", href: "/simulator" }],
    };
  }

  if (has("segment", "plan", "group", "engage")) {
    return {
      text: "Here is how current customers split by engagement.",
      table: { columns: ["Segment", "Customers", "Avg. risk"], rows: segments().filter((s) => s.group === "Engagement").map((s) => [s.name, formatNumber(s.customers), formatPercent(s.averageRisk, 0)]) },
      links: [{ label: "Open segmentation", href: "/segments" }],
    };
  }

  if (has("how many", "customers", "total")) {
    return { text: `You have ${formatNumber(currentCustomers.length)} current customers.`, links: [{ label: "View customers", href: "/customers" }] };
  }

  return { text: "I can answer questions about leaving risk, at-risk customers, LTV, revenue, segments and campaigns. You can also type a customer's full name to see their risk." };
}
