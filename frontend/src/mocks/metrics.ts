import type {
  Bucket, ChurnData, Customer, DashboardData, DateRange, Kpi, LtvData, Plan, RiskBand, Segment, SegmentId,
  SimulationInputs, SimulationPool, TimelinePoint,
} from "@/types";
import { DEFAULT_INPUTS, simulate } from "@/lib/simulate";
import { average, sum } from "@/lib/utils";
import { bandFor, currentCustomers, customers, monthlyChurnFrom } from "./customers";
import { AS_OF, DAY, fromIso } from "./dates";

const PLANS: Plan[] = ["Premium", "Business", "Free"];
const BANDS: RiskBand[] = ["low", "medium", "high", "critical"];

const records = customers.map((customer) => ({
  customer,
  signup: fromIso(customer.signupDate),
  cancelled: customer.cancelledDate ? fromIso(customer.cancelledDate) : Infinity,
}));

const activeAt = (time: number) => records.filter((r) => r.signup <= time && r.cancelled > time);
const cancelledBetween = (start: number, end: number) => records.filter((r) => r.cancelled > start && r.cancelled <= end);

const RANGE_DAYS: Record<DateRange, number> = { "7d": 7, "30d": 30, "90d": 90, "12m": 360 };
const STEP_DAYS: Record<DateRange, number> = { "7d": 1, "30d": 3, "90d": 9, "12m": 30 };

const dayFormat = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
const dayLabel = { format: (time: number) => dayFormat.format(time).replace("Sept", "Sep") };
const monthLabel = new Intl.DateTimeFormat("en-GB", { month: "short", timeZone: "UTC" });

function churnRateBetween(start: number, end: number, plan?: Plan) {
  const matches = (r: (typeof records)[number]) => !plan || r.customer.plan === plan;
  const opening = activeAt(start).filter(matches).length;
  const lost = cancelledBetween(start, end).filter((r) => matches(r) && r.signup <= start).length;
  return opening ? (lost / opening) * ((30 * DAY) / (end - start)) : 0;
}

export function timeline(range: DateRange): TimelinePoint[] {
  const step = STEP_DAYS[range] * DAY;
  const count = RANGE_DAYS[range] / STEP_DAYS[range];
  return Array.from({ length: count }, (_, i) => {
    const end = AS_OF - (count - 1 - i) * step;
    const start = end - step;
    const open = activeAt(end);
    return {
      label: range === "12m" ? monthLabel.format(end).slice(0, 3) : dayLabel.format(end),
      period: range === "7d" ? dayLabel.format(end) : `${dayLabel.format(start + DAY)} to ${dayLabel.format(end)}`,
      customers: open.length,
      mrr: sum(open, (r) => r.customer.mrr),
      newCustomers: records.filter((r) => r.signup > start && r.signup <= end).length,
      churned: cancelledBetween(start, end).length,
      churnRate: churnRateBetween(start, end),
    };
  });
}

/** Lifetime value as it stood at a past date, keeping today's forward estimate. */
function averageLtvAt(time: number) {
  return average(activeAt(time), (r) => (r.customer.mrr * (time - r.signup)) / DAY / 30 + r.customer.mrr * 11);
}

const atRiskCustomers = currentCustomers.filter((c) => c.churnProbability >= 0.35);
const byRisk = (a: Customer, b: Customer) => b.churnProbability - a.churnProbability;

export function simulationPool(minimumBand: SimulationInputs["minimumBand"]): SimulationPool {
  const included = BANDS.slice(BANDS.indexOf(minimumBand));
  // Free customers bring in no revenue, so they cannot change the result.
  const pool = currentCustomers.filter((c) => c.mrr > 0 && included.includes(c.riskBand));
  const mrr = sum(pool, (c) => c.mrr);
  return {
    customers: pool.length,
    mrr,
    monthlyChurn: mrr ? sum(pool, (c) => monthlyChurnFrom(c.churnProbability) * c.mrr) / mrr : 0,
  };
}

export function dashboard(range: DateRange): DashboardData {
  const days = RANGE_DAYS[range];
  const start = AS_OF - days * DAY;
  const before = start - days * DAY;
  const growth = timeline(range);
  const now = activeAt(AS_OF);
  const then = activeAt(start);
  const mrrNow = sum(now, (r) => r.customer.mrr);
  const mrrThen = sum(then, (r) => r.customer.mrr);
  const churnNow = churnRateBetween(start, AS_OF);
  const churnThen = churnRateBetween(before, start);
  const ltvThen = averageLtvAt(start);
  const step = (AS_OF - start) / 11;
  const points = Array.from({ length: 12 }, (_, i) => start + i * step);

  const kpis: Kpi[] = [
    { id: "customers", label: "Total customers", value: now.length, format: "number", change: now.length / then.length - 1, changeUnit: "%", higherIsBetter: true, trend: points.map((t) => activeAt(t).length) },
    { id: "churn", label: "Monthly leaving rate", value: churnNow, format: "percent", change: churnNow - churnThen, changeUnit: "pts", higherIsBetter: false, trend: points.map((t) => churnRateBetween(t - 30 * DAY, t)) },
    { id: "revenue", label: "Monthly revenue", value: mrrNow, format: "currency", change: mrrNow / mrrThen - 1, changeUnit: "%", higherIsBetter: true, trend: points.map((t) => sum(activeAt(t), (r) => r.customer.mrr)) },
    { id: "ltv", label: "Average LTV", value: average(currentCustomers, (c) => c.ltv), format: "currency", change: averageLtvAt(AS_OF) / ltvThen - 1, changeUnit: "%", higherIsBetter: true, trend: points.map(averageLtvAt) },
  ];

  return {
    kpis,
    growth,
    plans: PLANS.map((plan) => {
      const group = currentCustomers.filter((c) => c.plan === plan);
      return { plan, customers: group.length, mrr: sum(group, (c) => c.mrr), share: group.length / currentCustomers.length };
    }),
    atRisk: [...atRiskCustomers].sort(byRisk).slice(0, 5),
    revenueImpact: {
      atRiskCustomers: atRiskCustomers.length,
      atRiskMrr: sum(atRiskCustomers, (c) => c.mrr),
      result: simulate(simulationPool(DEFAULT_INPUTS.minimumBand), DEFAULT_INPUTS),
    },
  };
}

export function churn(range: DateRange): ChurnData {
  const start = AS_OF - RANGE_DAYS[range] * DAY;
  const lost = cancelledBetween(start, AS_OF);
  // Steps of 5 points line up with the edges of the risk bands.
  const distribution: Bucket[] = Array.from({ length: 20 }, (_, i) => ({
    label: `${i * 5}%`,
    period: `${i * 5} to ${i * 5 + 5}% risk`,
    band: bandFor((i * 5 + 1) / 100),
    count: currentCustomers.filter((c) => Math.min(19, Math.floor(c.churnProbability * 20 + 1e-9)) === i).length,
  }));
  const labels = [...new Set(atRiskCustomers.flatMap((c) => c.riskDrivers.map((d) => d.label)))].filter((l) => l !== "Base rate");
  return {
    churnRate: churnRateBetween(start, AS_OF),
    previousChurnRate: churnRateBetween(start - RANGE_DAYS[range] * DAY, start),
    churned: lost.length,
    mrrLost: sum(lost, (r) => r.customer.mrr),
    atRiskCustomers: atRiskCustomers.length,
    atRiskMrr: sum(atRiskCustomers, (c) => c.mrr),
    trend: timeline(range),
    distribution,
    bands: BANDS.map((band) => {
      const group = currentCustomers.filter((c) => c.riskBand === band);
      return { band, customers: group.length, mrr: sum(group, (c) => c.mrr), averageProbability: average(group, (c) => c.churnProbability) };
    }),
    drivers: labels
      .map((label) => ({
        label,
        customers: atRiskCustomers.filter((c) => c.riskDrivers.some((d) => d.label === label)).length,
        averagePoints: average(atRiskCustomers, (c) => c.riskDrivers.find((d) => d.label === label)?.points ?? 0),
      }))
      .sort((a, b) => b.averagePoints - a.averagePoints),
    byPlan: PLANS.map((plan) => ({
      plan,
      churnRate: churnRateBetween(start, AS_OF, plan),
      churned: lost.filter((r) => r.customer.plan === plan).length,
    })),
    highRisk: [...atRiskCustomers].sort(byRisk),
  };
}

export function ltv(): LtvData {
  const paying = currentCustomers.filter((c) => c.mrr > 0);
  const edges = [0, 10_000, 20_000, 30_000, 50_000, 75_000, 100_000, 150_000, Infinity];
  const names = ["Under ₹10K", "₹10K to 20K", "₹20K to 30K", "₹30K to 50K", "₹50K to 75K", "₹75K to 1L", "₹1L to 1.5L", "Over ₹1.5L"];
  const ranked = [...paying].sort((a, b) => b.ltv - a.ltv);
  const total = sum(ranked, (c) => c.ltv);
  const cuts = [0, Math.round(ranked.length * 0.1), Math.round(ranked.length * 0.4), ranked.length];
  const tierNames = [
    ["Top tier", "Highest 10% by LTV"],
    ["Core", "Next 30%"],
    ["Developing", "Remaining 60%"],
  ];
  return {
    averageLtv: average(currentCustomers, (c) => c.ltv),
    averagePredicted: average(currentCustomers, (c) => c.predictedLtv),
    averageToDate: average(currentCustomers, (c) => c.revenueToDate),
    totalPredicted: sum(currentCustomers, (c) => c.predictedLtv),
    distribution: names.map((label, i) => ({ label, count: paying.filter((c) => c.ltv >= edges[i] && c.ltv < edges[i + 1]).length })),
    byPlan: PLANS.map((plan) => {
      const group = currentCustomers.filter((c) => c.plan === plan);
      return { plan, customers: group.length, toDate: sum(group, (c) => c.revenueToDate), predicted: sum(group, (c) => c.predictedLtv), mrr: sum(group, (c) => c.mrr) };
    }),
    tiers: tierNames.map(([label, description], i) => {
      const group = ranked.slice(cuts[i], cuts[i + 1]);
      const value = sum(group, (c) => c.ltv);
      return { label, description, customers: group.length, ltv: value, share: value / total };
    }),
    top: ranked.slice(0, 50),
  };
}

const HIGH_VALUE = 100_000;

export const SEGMENT_RULES: { id: SegmentId; name: string; group: Segment["group"]; rule: string; test: (c: Customer) => boolean }[] = [
  { id: "premium", name: "Premium", group: "Plan", rule: "On the Premium plan", test: (c) => c.plan === "Premium" },
  { id: "business", name: "Business", group: "Plan", rule: "On the Business plan", test: (c) => c.plan === "Business" },
  { id: "free", name: "Free", group: "Plan", rule: "On the Free plan", test: (c) => c.plan === "Free" },
  { id: "high-value", name: "High value", group: "Value and risk", rule: "LTV of ₹1L or more", test: (c) => c.ltv >= HIGH_VALUE },
  { id: "at-risk", name: "At risk", group: "Value and risk", rule: "Leaving risk of 35% or more", test: (c) => c.churnProbability >= 0.35 },
  { id: "power-users", name: "Power users", group: "Engagement", rule: "Engagement score 70 or more", test: (c) => c.engagement >= 70 },
  { id: "steady", name: "Steady", group: "Engagement", rule: "Engagement score 45 to 69", test: (c) => c.engagement >= 45 && c.engagement < 70 },
  { id: "drifting", name: "Drifting", group: "Engagement", rule: "Engagement score 25 to 44", test: (c) => c.engagement >= 25 && c.engagement < 45 },
  { id: "dormant", name: "Dormant", group: "Engagement", rule: "Engagement score under 25", test: (c) => c.engagement < 25 },
];

export function segmentMembers(id: SegmentId) {
  const rule = SEGMENT_RULES.find((s) => s.id === id);
  return rule ? currentCustomers.filter(rule.test) : [];
}

export function segments(): Segment[] {
  return SEGMENT_RULES.map(({ id, name, group, rule }) => {
    const members = segmentMembers(id);
    const share = (plan: Plan) => members.filter((c) => c.plan === plan).length / (members.length || 1);
    return {
      id, name, group, rule,
      customers: members.length,
      share: members.length / currentCustomers.length,
      mrr: sum(members, (c) => c.mrr),
      averageLtv: average(members, (c) => c.ltv),
      averageEngagement: average(members, (c) => c.engagement),
      averageRisk: average(members, (c) => c.churnProbability),
      planMix: { Premium: share("Premium"), Business: share("Business"), Free: share("Free") },
      top: [...members].sort((a, b) => b.ltv - a.ltv || byRisk(a, b)).slice(0, 5),
    };
  });
}
