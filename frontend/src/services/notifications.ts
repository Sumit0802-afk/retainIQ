import type { AppNotification } from "@/types";
import { formatCurrency } from "@/lib/format";
import { churn } from "@/mocks/metrics";
import { models } from "@/mocks/models";
import { request } from "./client";

export const getNotifications = () =>
  request<AppNotification[]>({
    path: "/notifications",
    mock: () => {
      const risk = churn("30d");
      const top = risk.highRisk[0];
      const watched = models.find((m) => m.status === "watch");
      return [
        { id: `risk-${top.id}`, title: `${top.name} is now at critical risk`, detail: `Leaving risk is ${Math.round(top.churnProbability * 100)}%, with ${formatCurrency(top.ltv)} LTV.`, href: `/customers/${top.id}`, when: "Today" },
        { id: "campaign-winter", title: "Winter check-in has replies", detail: "Customers are accepting the offer. See results against the holdout.", href: "/campaigns/cmp_winter-checkin", when: "Yesterday" },
        ...(watched ? [{ id: `model-${watched.version}`, title: `${watched.name} needs a look`, detail: watched.statusReason, href: "/models", when: "8 Dec" }] : []),
      ];
    },
  });
