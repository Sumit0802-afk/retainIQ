import { createPersistentStore } from "@/lib/persistent-store";
import type {
  Conversation, NotificationSettings, OrganizationSettings, ProfileSettings, Scenario,
} from "@/types";
import { DEFAULT_INPUTS } from "@/lib/simulate";

/** Browser-local preferences and drafts. Move these to the API when user accounts exist. */
export const profileStore = createPersistentStore<ProfileSettings>("profile", {
  name: "Sumit Bhamu", email: "sumit@retainiq.example", role: "Admin", phone: "",
});

export const organizationStore = createPersistentStore<OrganizationSettings>("organization", {
  name: "RetainIQ Demo Workspace", website: "https://retainiq.example", industry: "Software", size: "11 to 50", timezone: "Asia/Kolkata",
});

export const notificationSettingsStore = createPersistentStore<NotificationSettings>("notification-settings", {
  riskAlerts: true, campaignUpdates: true, weeklySummary: true, modelAlerts: false, riskThreshold: 60,
});

export const readNotificationsStore = createPersistentStore<string[]>("read-notifications", []);
export const sidebarStore = createPersistentStore<{ collapsed: boolean }>("sidebar", { collapsed: false });

export const chatStore = createPersistentStore<{ activeId: string | null; conversations: Conversation[] }>("chat", {
  activeId: null, conversations: [],
});

export const scenarioStore = createPersistentStore<Scenario[]>("scenarios", [
  { id: "cautious", name: "Critical only", inputs: { ...DEFAULT_INPUTS, minimumBand: "critical", reachPercent: 90, saveRatePercent: 25, discountPercent: 10 } },
  { id: "balanced", name: "High and critical", inputs: DEFAULT_INPUTS },
  { id: "wide", name: "Wide reach, bigger discount", inputs: { ...DEFAULT_INPUTS, minimumBand: "medium", reachPercent: 80, saveRatePercent: 45, discountPercent: 25, discountMonths: 6 } },
]);

export type Theme = "slate" | "midnight" | "light";
export const themeStore = createPersistentStore<Theme>("theme", "slate");
