import type { ChurnData, DashboardData, DateRange, LtvData, Segment, SimulationInputs, SimulationPool } from "@/types";
import * as metrics from "@/mocks/metrics";
import { request } from "./client";

export const getDashboard = (range: DateRange) =>
  request<DashboardData>({ path: `/analytics/dashboard?range=${range}`, mock: () => metrics.dashboard(range) });

export const getChurn = (range: DateRange) =>
  request<ChurnData>({ path: `/analytics/churn?range=${range}`, mock: () => metrics.churn(range) });

export const getLtv = () => request<LtvData>({ path: "/analytics/ltv", mock: metrics.ltv });

export const getSegments = () => request<Segment[]>({ path: "/segments", mock: metrics.segments });

export type SimulationPools = Record<SimulationInputs["minimumBand"], SimulationPool>;

export const getSimulationPools = () =>
  request<SimulationPools>({
    path: "/simulator/pools",
    mock: () => ({
      medium: metrics.simulationPool("medium"),
      high: metrics.simulationPool("high"),
      critical: metrics.simulationPool("critical"),
    }),
  });
