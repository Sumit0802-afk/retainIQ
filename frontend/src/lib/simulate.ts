import type { SimulationInputs, SimulationPool, SimulationResult } from "@/types";

export const DEFAULT_INPUTS: SimulationInputs = {
  minimumBand: "high",
  reachPercent: 70,
  saveRatePercent: 35,
  discountPercent: 15,
  discountMonths: 3,
  costPerCustomer: 120,
  horizonMonths: 12,
};

/**
 * Compares doing nothing with running a retention campaign.
 * Each month the pool shrinks by `monthlyChurn`. Reached customers churn at a
 * rate reduced by the save rate, and pay the discounted price while it lasts.
 */
export function simulate(pool: SimulationPool, inputs: SimulationInputs): SimulationResult {
  const reach = inputs.reachPercent / 100;
  const discount = inputs.discountPercent / 100;
  const keepBase = 1 - pool.monthlyChurn;
  const keepReached = 1 - pool.monthlyChurn * (1 - inputs.saveRatePercent / 100);
  const reached = Math.round(pool.customers * reach);
  const contactCost = reached * inputs.costPerCustomer;

  let grossSaved = 0;
  let discountCost = 0;
  const months: SimulationResult["months"] = [];

  for (let month = 1; month <= inputs.horizonMonths; month++) {
    const baseline = pool.mrr * keepBase ** month;
    const reachedRevenue = pool.mrr * reach * keepReached ** month;
    const given = month <= inputs.discountMonths ? reachedRevenue * discount : 0;
    const scenario = pool.mrr * (1 - reach) * keepBase ** month + reachedRevenue - given;
    discountCost += given;
    grossSaved += scenario + given - baseline;
    const cumulativeNet = grossSaved - discountCost - contactCost;
    months.push({ label: `M${month}`, baseline, scenario, cumulativeNet });
  }

  const spend = discountCost + contactCost;
  const netSaved = grossSaved - spend;
  return {
    pool,
    reached,
    retained: Math.round(pool.customers * reach * (keepReached ** inputs.horizonMonths - keepBase ** inputs.horizonMonths)),
    grossSaved,
    discountCost,
    contactCost,
    netSaved,
    returnOnSpend: spend > 0 ? netSaved / spend : null,
    // The month after which the total stays positive, not a brief crossing.
    breakEvenMonth: netSaved > 0 ? (months.findLastIndex((m) => m.cumulativeNet <= 0) + 2) : null,
    months,
  };
}
