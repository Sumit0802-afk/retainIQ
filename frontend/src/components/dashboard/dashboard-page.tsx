"use client";

import { CommandCenter } from "@/components/dashboard/command-center";
import { DashboardView } from "@/components/dashboard/dashboard-view";
import { isMock } from "@/services/client";

/** The command center needs the API. Sample mode keeps the simpler dashboard. */
export const DashboardPage = isMock ? DashboardView : CommandCenter;
