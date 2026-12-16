import type { BillingCycle, Customer, Plan, RiskBand, RiskDriver } from "@/types";
import { sum } from "@/lib/utils";
import { AS_OF, DAY, toIso } from "./dates";

/** Seeded generator, so the dataset is identical on every load. */
function createRandom(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const FIRST = "Aarav Aditi Akash Amrita Ananya Arjun Bhavna Chetan Deepika Dev Divya Farhan Gaurav Harini Imran Isha Jatin Kabir Kavya Kiran Lakshmi Manish Meera Mohit Naina Neha Nikhil Pallavi Pooja Pranav Priya Rahul Ritika Sahil Sanjana Shreya Siddharth Tanvi Uday Vidya Vikram Yash Zoya Fatima Joseph Harpreet".split(" ");
const LAST = "Agarwal Bansal Bhatt Chatterjee Chopra Das Desai Fernandes Ghosh Gupta Iyer Jain Joshi Khan Kulkarni Malhotra Mehta Menon Mishra Nair Naidu Pillai Rao Reddy Saxena Shah Sharma Singh Srinivasan Thomas Trivedi Verma".split(" ");
const COMPANY_A = "Tarang Nivara Kesar Banyan Monsoon Indus Saffron Lotus Meridian Aravalli Coral Teak Pinecone Harbour Juniper Cobalt Maple Nimbus Orchard Quill Riverstone Sundial Tidal Vermilion Willow".split(" ");
const COMPANY_B = "Labs Logistics Retail Health Foods Studio Analytics Textiles Learning Travel Finance Homes Motors Media Systems".split(" ");
const CITIES = "Bengaluru Mumbai Delhi Pune Hyderabad Chennai Kolkata Ahmedabad Jaipur Kochi Indore Chandigarh".split(" ");

const PREMIUM_PRICE = 999;
const BUSINESS_SEAT_PRICE = 249;

export function bandFor(probability: number): RiskBand {
  if (probability >= 0.6) return "critical";
  if (probability >= 0.35) return "high";
  if (probability >= 0.15) return "medium";
  return "low";
}

interface Signals {
  engagement: number;
  paymentFailures90d: number;
  supportTickets90d: number;
  lastActiveDays: number;
}

/** A transparent points formula that stands in for the churn model. */
function scoreRisk(s: Signals): RiskDriver[] {
  const drivers: RiskDriver[] = [
    { label: "Low engagement", detail: `Engagement score ${s.engagement} of 100`, points: 0.62 * (1 - s.engagement / 100) ** 2.6 },
    { label: "Failed payments", detail: `${s.paymentFailures90d} in the last 90 days`, points: 0.12 * Math.max(0, s.paymentFailures90d - 1) },
    { label: "Support tickets", detail: `${s.supportTickets90d} in the last 90 days`, points: 0.04 * Math.max(0, s.supportTickets90d - 2) },
    { label: "Inactivity", detail: `Last active ${s.lastActiveDays} days ago`, points: s.lastActiveDays > 30 ? 0.14 : 0 },
    { label: "Base rate", detail: "Applied to every customer", points: 0.01 },
  ];
  return drivers.filter((d) => d.points >= 0.005).sort((a, b) => b.points - a.points);
}

/** Monthly cancellation rate used wherever revenue is projected forward. */
export const monthlyChurnFrom = (probability: number) => probability * 0.5;

interface Seed extends Signals {
  id: string;
  name: string;
  company: string;
  city: string;
  plan: Plan;
  billingCycle: BillingCycle;
  seats: number;
  signup: number;
  cancelled: number | null;
  weeklyUsage: number[];
  cap: number;
}

function build(seed: Seed): Customer {
  const { signup, cancelled, cap, ...rest } = seed;
  const mrr = seed.plan === "Free" ? 0 : seed.plan === "Premium" ? PREMIUM_PRICE : seed.seats * BUSINESS_SEAT_PRICE;
  let riskDrivers = scoreRisk(seed);
  const raw = sum(riskDrivers, (d) => d.points);
  if (raw > cap) riskDrivers = riskDrivers.map((d) => ({ ...d, points: (d.points * cap) / raw }));
  const churnProbability = Math.min(raw, cap);
  const revenueToDate = Math.round((mrr * ((cancelled ?? AS_OF) - signup)) / DAY / 30);
  let predictedLtv = 0;
  if (!cancelled) {
    const keep = 1 - monthlyChurnFrom(churnProbability);
    for (let month = 1; month <= 12; month++) predictedLtv += mrr * keep ** month;
  }
  predictedLtv = Math.round(predictedLtv);
  return {
    ...rest,
    email: `${seed.name.toLowerCase().replace(" ", ".")}@${seed.company.toLowerCase().replace(/\s/g, "")}.example`,
    mrr,
    signupDate: toIso(signup),
    cancelledDate: cancelled ? toIso(cancelled) : null,
    status: cancelled ? "cancelled" : seed.paymentFailures90d >= 2 ? "past_due" : "active",
    churnProbability,
    riskBand: bandFor(churnProbability),
    riskDrivers,
    revenueToDate,
    predictedLtv,
    ltv: revenueToDate + predictedLtv,
  };
}

function usage(random: () => number, engagement: number, fading: boolean) {
  return Array.from({ length: 12 }, (_, week) => {
    const fade = fading ? 1 - (week / 11) * 0.8 : 1;
    return Math.max(0, Math.round((engagement / 100) * 42 * fade * (0.75 + random() * 0.5) + (fading ? 6 * fade : 0)));
  });
}

function generate(count: number): Customer[] {
  const random = createRandom(20261215);
  const pick = <T,>(items: T[]) => items[Math.floor(random() * items.length)];
  const poisson = (mean: number) => {
    let k = 0;
    for (let p = random(); p > Math.exp(-mean) && k < 8; k++) p *= random();
    return k;
  };

  const featured: Omit<Seed, "id" | "weeklyUsage">[] = [
    { name: "Sneha Kumar", company: "Banyan Retail", city: "Bengaluru", plan: "Business", billingCycle: "Monthly", seats: 18, signup: AS_OF - 320 * DAY, cancelled: null, engagement: 6, paymentFailures90d: 4, supportTickets90d: 2, lastActiveDays: 41, cap: 0.92 },
    { name: "Rohit Kapoor", company: "Monsoon Travel", city: "Mumbai", plan: "Business", billingCycle: "Monthly", seats: 14, signup: AS_OF - 410 * DAY, cancelled: null, engagement: 8, paymentFailures90d: 3, supportTickets90d: 5, lastActiveDays: 37, cap: 0.87 },
    { name: "Anjali Patel", company: "Saffron Foods", city: "Ahmedabad", plan: "Premium", billingCycle: "Monthly", seats: 1, signup: AS_OF - 530 * DAY, cancelled: null, engagement: 9, paymentFailures90d: 3, supportTickets90d: 5, lastActiveDays: 46, cap: 0.84 },
  ];

  const customers: Customer[] = featured.map((f, i) =>
    build({ ...f, id: `CUST${String(i + 1).padStart(7, "0")}`, weeklyUsage: usage(random, f.engagement, true) }),
  );

  for (let i = customers.length; i < count; i++) {
    const age = Math.floor(2 + 1090 * random() ** 1.5);
    const signup = AS_OF - age * DAY;
    const roll = random();
    const plan: Plan = roll < 0.42 ? "Premium" : roll < 0.74 ? "Business" : "Free";
    const base = (random() + random() + random()) / 3;
    const engagement = Math.round(Math.min(98, Math.max(4, base * 100 + (plan === "Free" ? -10 : 4))));
    const hazard = 0.006 + 0.075 * (1 - engagement / 100) ** 2 + (plan === "Free" ? 0.008 : 0);
    const life = Math.floor((-Math.log(1 - random()) / hazard) * 30);
    const cancelled = life < age ? signup + Math.max(1, life) * DAY : null;
    const fading = engagement < 35;
    customers.push(
      build({
        id: `CUST${String(i + 1).padStart(7, "0")}`,
        name: `${pick(FIRST)} ${pick(LAST)}`,
        company: `${pick(COMPANY_A)} ${pick(COMPANY_B)}`,
        city: pick(CITIES),
        plan,
        billingCycle: plan !== "Free" && random() < 0.28 ? "Annual" : "Monthly",
        seats: plan === "Business" ? 4 + Math.floor(random() ** 2 * 40) : 1,
        signup,
        cancelled,
        engagement,
        paymentFailures90d: plan === "Free" ? 0 : poisson(0.5),
        supportTickets90d: poisson(1.2),
        lastActiveDays: Math.floor(random() ** 2 * (engagement < 30 ? 75 : engagement < 55 ? 22 : 7)),
        weeklyUsage: usage(random, engagement, fading),
        cap: 0.83,
      }),
    );
  }
  return customers;
}

export const customers = generate(1900);
export const currentCustomers = customers.filter((c) => !c.cancelledDate);
