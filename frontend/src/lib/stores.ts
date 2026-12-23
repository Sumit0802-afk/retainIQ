import { createPersistentStore } from "@/lib/persistent-store";
import type { Conversation, NotificationSettings, Scenario } from "@/types";
import { DEFAULT_INPUTS } from "@/lib/simulate";

/** Browser-local preferences and drafts. Stores marked perUser keep one copy for each signed-in user. */
export const notificationSettingsStore = createPersistentStore<NotificationSettings>("notification-settings", {
  riskAlerts: true, campaignUpdates: true, weeklySummary: true, modelAlerts: false, riskThreshold: 60,
}, { perUser: true });

export const readNotificationsStore = createPersistentStore<string[]>("read-notifications", [], { perUser: true });
/** The assistant beside the dashboard, on wide screens. */
export const dashboardAssistantStore = createPersistentStore<{ open: boolean }>("dashboard-assistant", { open: true });
export const sidebarStore = createPersistentStore<{ collapsed: boolean }>("sidebar", { collapsed: false });

export const chatStore = createPersistentStore<{ activeId: string | null; conversations: Conversation[] }>("chat", {
  activeId: null, conversations: [],
}, { perUser: true });

export const scenarioStore = createPersistentStore<Scenario[]>("scenarios", [
  { id: "cautious", name: "Critical only", inputs: { ...DEFAULT_INPUTS, minimumBand: "critical", reachPercent: 90, saveRatePercent: 25, discountPercent: 10 } },
  { id: "balanced", name: "High and critical", inputs: DEFAULT_INPUTS },
  { id: "wide", name: "Wide reach, bigger discount", inputs: { ...DEFAULT_INPUTS, minimumBand: "medium", reachPercent: 80, saveRatePercent: 45, discountPercent: 25, discountMonths: 6 } },
], { perUser: true });

export type Theme = "slate" | "midnight" | "light";
export const themeStore = createPersistentStore<Theme>("theme", "slate");
