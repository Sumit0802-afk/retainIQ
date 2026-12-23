import type { UserRole } from "@/types";
import type { DashboardViewName, SavedLayouts, Widget } from "@/types/dashboard";

/** Every widget, with its width out of 6 columns on wide screens. */
export const WIDGETS = [
  { id: "kpis", title: "Key figures", help: "12 cards with trends and comparisons", span: 6 },
  { id: "insights", title: "AI insights", help: "What changed, why it matters and what to do", span: 6 },
  { id: "actions", title: "Recommended actions", help: "Next steps with the customers they concern", span: 6 },
  { id: "risk-overview", title: "Customer risk overview", help: "Customers sorted by leaving risk", span: 6 },
  { id: "churn-trend", title: "Churn trend", help: "Leaving rate over time", span: 3 },
  { id: "revenue-growth", title: "Revenue growth", help: "Monthly revenue gained and lost", span: 3 },
  { id: "retention-trend", title: "Retention trend", help: "Customers and revenue kept", span: 3 },
  { id: "mrr-trend", title: "MRR trend", help: "Monthly recurring revenue over time", span: 3 },
  { id: "revenue-at-risk", title: "Revenue at risk over time", help: "Scores on earlier dates", span: 3 },
  { id: "new-vs-lost", title: "New and lost customers", help: "Who joined and who left", span: 3 },
  { id: "risk-distribution", title: "Risk distribution", help: "Customers at each risk level", span: 2 },
  { id: "segments", title: "Segments", help: "Customers by plan, value and engagement", span: 2 },
  { id: "ltv-distribution", title: "LTV distribution", help: "How much customers are worth", span: 2 },
  { id: "cohorts", title: "Cohort retention", help: "How long each month's new customers stay", span: 6 },
  { id: "revenue", title: "Revenue intelligence", help: "Forecast, comparison and revenue by segment", span: 6 },
  { id: "health", title: "Customer health", help: "Usage, payments and support in one score", span: 6 },
] as const;

export type WidgetId = (typeof WIDGETS)[number]["id"];
export interface LayoutItem extends Widget {
  id: WidgetId;
}

export const widgetById = Object.fromEntries(WIDGETS.map((w) => [w.id, w])) as Record<WidgetId, (typeof WIDGETS)[number]>;

export const VIEW_LABELS: Record<DashboardViewName, string> = { admin: "Admin view", manager: "Manager view", analyst: "Analyst view" };

/** What each view shows to start with, in order. The rest is hidden, and can be switched on. */
const PRESETS: Record<DashboardViewName, WidgetId[]> = {
  admin: ["kpis", "insights", "actions", "risk-overview", "churn-trend", "revenue-growth", "retention-trend", "mrr-trend", "revenue-at-risk", "new-vs-lost", "risk-distribution", "segments", "ltv-distribution", "cohorts", "revenue", "health"],
  manager: ["kpis", "actions", "risk-overview", "insights", "health", "risk-distribution", "segments", "ltv-distribution", "churn-trend", "new-vs-lost"],
  analyst: ["kpis", "churn-trend", "retention-trend", "revenue-growth", "mrr-trend", "revenue-at-risk", "new-vs-lost", "cohorts", "risk-distribution", "segments", "ltv-distribution", "revenue", "health", "insights", "risk-overview"],
};

export const ROLE_VIEWS: Record<UserRole, DashboardViewName> = { admin: "admin", member: "manager", viewer: "analyst" };

export function defaultLayout(view: DashboardViewName): LayoutItem[] {
  const shown = PRESETS[view];
  return [...shown.map((id) => ({ id, visible: true })), ...WIDGETS.filter((w) => !shown.includes(w.id)).map((w) => ({ id: w.id, visible: false }))];
}

/** Someone's saved arrangement. Widgets that were removed since are dropped, and new ones are added at the end. */
export function layoutFor(view: DashboardViewName, saved: SavedLayouts["layouts"] | undefined): LayoutItem[] {
  const items = saved?.[view];
  if (!items) return defaultLayout(view);
  const kept = items.filter((item): item is LayoutItem => item.id in widgetById);
  return [...kept, ...defaultLayout(view).filter((item) => !kept.some((k) => k.id === item.id))];
}

const COLUMNS = 6;

/** Widths for the visible widgets. The last one in a row grows to fill it, so that no gap is left. */
export function arrange(items: LayoutItem[]): { id: WidgetId; span: number }[] {
  const placed: { id: WidgetId; span: number }[] = [];
  let used = 0;
  for (const { id, visible } of items) {
    if (!visible) continue;
    const { span } = widgetById[id];
    if (used + span > COLUMNS) {
      placed[placed.length - 1].span += COLUMNS - used;
      used = 0;
    }
    placed.push({ id, span });
    used = (used + span) % COLUMNS;
  }
  if (used) placed[placed.length - 1].span += COLUMNS - used;
  return placed;
}
