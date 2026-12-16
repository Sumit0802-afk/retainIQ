import type { Campaign, CampaignResults, SegmentId } from "@/types";
import { segmentMembers } from "./metrics";

function results(
  audience: number, holdoutPercent: number, weeks: number,
  rates: { open: number; accept: number; treated: number; holdout: number; value: number; cost: number },
): CampaignResults {
  const contacted = Math.round(audience * (1 - holdoutPercent / 100));
  const accepted = Math.round(contacted * rates.accept);
  const retained = Math.round(contacted * (rates.treated - rates.holdout));
  const share = (week: number) => 1 - (1 - week / weeks) ** 1.8;
  return {
    contacted,
    opened: Math.round(contacted * rates.open),
    accepted,
    retained,
    treatedRetention: rates.treated,
    holdoutRetention: rates.holdout,
    revenueRetained: retained * rates.value,
    spend: contacted * rates.cost,
    weekly: Array.from({ length: weeks }, (_, i) => ({
      label: `Week ${i + 1}`,
      contacted: Math.round(contacted * share(i + 1)),
      accepted: Math.round(accepted * share(i + 1)),
    })),
  };
}

const size = (id: SegmentId) => segmentMembers(id).length;

export const campaigns: Campaign[] = [
  {
    id: "cmp_winter-checkin", name: "Winter check-in for at-risk accounts", segment: "at-risk", channel: "Email", offer: "Discount", discountPercent: 15,
    message: "Hi {first_name}, we noticed things have been quiet at {company}. Here is 15% off your next three months while we help you get back on track.",
    status: "active", startDate: "2026-11-24", endDate: "2026-12-31", audience: size("at-risk"), holdoutPercent: 10, owner: "Sumit Bhamu",
    results: results(size("at-risk"), 10, 3, { open: 0.54, accept: 0.21, treated: 0.71, holdout: 0.58, value: 18_400, cost: 95 }),
  },
  {
    id: "cmp_dormant-nudge", name: "Dormant account nudge", segment: "dormant", channel: "WhatsApp", offer: "Onboarding session", discountPercent: 0,
    message: "Hi {first_name}, would a 20-minute setup session help? Pick a time that suits you and we will walk through it together.",
    status: "active", startDate: "2026-12-01", endDate: "2027-01-10", audience: size("dormant"), holdoutPercent: 15, owner: "Priya Menon",
    results: results(size("dormant"), 15, 2, { open: 0.72, accept: 0.13, treated: 0.66, holdout: 0.59, value: 9_800, cost: 60 }),
  },
  {
    id: "cmp_business-review", name: "Quarterly review calls", segment: "high-value", channel: "Account manager call", offer: "No offer", discountPercent: 0,
    message: "Review usage with {company}, confirm their goals for next quarter and note any open issues.",
    status: "paused", startDate: "2026-11-10", endDate: "2026-12-20", audience: size("high-value"), holdoutPercent: 0, owner: "Arjun Rao",
    results: results(size("high-value"), 0, 4, { open: 0.83, accept: 0.46, treated: 0.97, holdout: 0.94, value: 1_42_000, cost: 850 }),
  },
  {
    id: "cmp_free-upgrade", name: "Premium trial for Free plan", segment: "free", channel: "In-app", offer: "Plan upgrade trial", discountPercent: 0,
    message: "Try Premium free for 14 days. No card needed.",
    status: "scheduled", startDate: "2027-01-05", endDate: "2027-01-31", audience: size("free"), holdoutPercent: 10, owner: "Priya Menon", results: null,
  },
  {
    id: "cmp_drift-tips", name: "Feature tips for drifting customers", segment: "drifting", channel: "Email", offer: "No offer", discountPercent: 0,
    message: "Hi {first_name}, three features teams like {company} use every week.",
    status: "draft", startDate: "2027-01-12", endDate: "2027-02-12", audience: size("drifting"), holdoutPercent: 20, owner: "Sumit Bhamu", results: null,
  },
  {
    id: "cmp_diwali", name: "Diwali loyalty offer", segment: "premium", channel: "Email", offer: "Discount", discountPercent: 20,
    message: "Happy Diwali, {first_name}. Renew for a year and take 20% off.",
    status: "completed", startDate: "2026-10-20", endDate: "2026-11-15", audience: size("premium"), holdoutPercent: 10, owner: "Sumit Bhamu",
    results: results(size("premium"), 10, 4, { open: 0.61, accept: 0.18, treated: 0.96, holdout: 0.93, value: 10_200, cost: 45 }),
  },
  {
    id: "cmp_payment-recovery", name: "Failed payment recovery", segment: "at-risk", channel: "WhatsApp", offer: "No offer", discountPercent: 0,
    message: "Hi {first_name}, your last payment did not go through. Update your details to keep {company} running.",
    status: "completed", startDate: "2026-09-01", endDate: "2026-09-30", audience: 96, holdoutPercent: 10, owner: "Arjun Rao",
    results: results(96, 10, 4, { open: 0.79, accept: 0.38, treated: 0.78, holdout: 0.6, value: 16_900, cost: 40 }),
  },
];
