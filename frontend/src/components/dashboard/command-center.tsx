"use client";

import { useEffect, useMemo, useRef, useState, type ComponentType, type ReactNode } from "react";
import { LayoutDashboard, SlidersHorizontal } from "lucide-react";
import { toast } from "sonner";
import { ChatPanel } from "@/components/assistant/chat-panel";
import { DashboardProvider, type OpenList } from "@/components/dashboard/context";
import { CustomerListDialog } from "@/components/dashboard/customer-list-dialog";
import { CustomizeSheet } from "@/components/dashboard/customize-sheet";
import { CohortRetention, LtvDistribution, RiskDistribution, SegmentDistribution } from "@/components/dashboard/distribution-charts";
import { FilterBar } from "@/components/dashboard/filter-bar";
import { useDashboardFilters } from "@/components/dashboard/filters";
import { HealthPanel } from "@/components/dashboard/health-panel";
import { ActionsPanel, InsightsPanel } from "@/components/dashboard/insights-panel";
import { KpiGrid } from "@/components/dashboard/kpi-grid";
import { RevenuePanel } from "@/components/dashboard/revenue-panel";
import { RiskOverview } from "@/components/dashboard/risk-overview";
import { ChurnTrend, MrrTrend, NewVsLost, RetentionTrend, RevenueAtRiskTrend, RevenueGrowth } from "@/components/dashboard/trend-charts";
import { arrange, layoutFor, ROLE_VIEWS, VIEW_LABELS, type LayoutItem, type WidgetId } from "@/components/dashboard/widgets";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { Async, EmptyState, Skeleton } from "@/components/ui/states";
import { useResource } from "@/hooks/use-resource";
import { formatDate } from "@/lib/format";
import { useStore } from "@/lib/persistent-store";
import { useAccount } from "@/lib/session";
import { dashboardAssistantStore } from "@/lib/stores";
import { cn } from "@/lib/utils";
import { generateInsights, getHistory, getInsights, getLayouts, getOverview, resetLayout, saveLayout } from "@/services/dashboard";
import type { DashboardViewName, InsightReport, SavedLayouts } from "@/types/dashboard";

const SPANS: Record<number, string> = { 2: "@3xl:col-span-2", 3: "@3xl:col-span-3", 4: "@3xl:col-span-4", 5: "@3xl:col-span-5", 6: "@3xl:col-span-6" };
const VIEW_OPTIONS = (Object.keys(VIEW_LABELS) as DashboardViewName[]).map((value) => ({ value, label: VIEW_LABELS[value] }));
/** A phone shows this many widgets until someone asks for the rest. One column of all 16 is over 20 screens long. */
const PHONE_WIDGETS = 8;
/** The API's name for scores that don't come from a trained model. */
const FORMULA = "Rule-based baseline";

/** These need nothing beyond what the dashboard already loaded. */
const WIDGET_VIEWS: Partial<Record<WidgetId, ComponentType>> = {
  kpis: KpiGrid, "risk-overview": RiskOverview, "churn-trend": ChurnTrend, "revenue-growth": RevenueGrowth, "retention-trend": RetentionTrend, "mrr-trend": MrrTrend,
  "revenue-at-risk": RevenueAtRiskTrend, "new-vs-lost": NewVsLost, "risk-distribution": RiskDistribution, segments: SegmentDistribution, "ltv-distribution": LtvDistribution,
  cohorts: CohortRetention, revenue: RevenuePanel, health: HealthPanel,
};

/** Draws a widget once it is about to be seen, so that the page opens quickly. */
function WhenNear({ height, children }: { height: string; children: ReactNode }) {
  const [near, setNear] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (near || !box.current) return;
    const observer = new IntersectionObserver((entries) => entries.some((e) => e.isIntersecting) && setNear(true), { rootMargin: "500px" });
    observer.observe(box.current);
    return () => observer.disconnect();
  }, [near]);
  return near ? children : <div ref={box} aria-hidden><Skeleton className={height} /></div>;
}

const DashboardSkeleton = () => (
  <div className="grid gap-4" aria-hidden>
    <div className="grid grid-cols-2 gap-3 sm:gap-4 @2xl:grid-cols-3 @4xl:grid-cols-4 @7xl:grid-cols-6">{Array.from({ length: 12 }, (_, i) => <Skeleton key={i} className="h-36" />)}</div>
    <Skeleton className="h-72" />
    <div className="grid gap-4 @3xl:grid-cols-2"><Skeleton className="h-80" /><Skeleton className="h-80" /></div>
  </div>
);

/** This person's own arrangement of widgets, kept in their account. */
function useLayouts(fallback: DashboardViewName) {
  const resource = useResource(getLayouts, undefined);
  const [changed, setChanged] = useState<SavedLayouts>();
  const saved = changed ?? resource.data;
  const view = saved?.activeView ?? fallback;

  async function attempt(change: () => Promise<SavedLayouts>, before?: SavedLayouts) {
    try {
      setChanged(await change());
      return true;
    } catch (error) {
      if (before) setChanged(before);
      toast.error(error instanceof Error ? error.message : "Your layout wasn't saved. Try again.");
      return false;
    }
  }

  return {
    view,
    layout: layoutFor(view, saved?.layouts),
    // Without a saved layout the default one is still useful, so a failure here doesn't stop the page.
    ready: Boolean(saved || resource.error),
    switchTo(next: DashboardViewName) {
      const before = saved ?? { activeView: null, layouts: {} };
      setChanged({ ...before, activeView: next });
      void attempt(() => saveLayout(next), before);
    },
    save: (layout: LayoutItem[]) => attempt(() => saveLayout(view, layout)),
    reset: () => attempt(async () => {
      await resetLayout(view);
      return { activeView: view, layouts: { ...saved?.layouts, [view]: undefined } };
    }),
  };
}

/** The insights for these filters. New ones replace them on screen until the filters change. */
function useInsights(scope: Parameters<typeof getInsights>[0], wanted: boolean) {
  const key = JSON.stringify(scope);
  const saved = useResource(wanted ? getInsights : nothingToLoad, scope);
  const [fresh, setFresh] = useState<{ key: string; report: InsightReport }>();
  const [generatingKey, setGeneratingKey] = useState<string>();
  const resource = fresh?.key === key ? { ...saved, data: fresh.report, error: undefined, loading: false, refreshing: false } : { ...saved, data: saved.data ?? undefined };

  async function generate() {
    setGeneratingKey(key);
    try {
      const report = await generateInsights(scope);
      setFresh({ key, report });
      if (report.source === "gemini" && !report.note) toast.success("New insights are ready.");
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "New insights weren't generated. Try again.");
    } finally {
      setGeneratingKey(undefined);
    }
  }

  return { resource, generating: generatingKey === key, generate: () => void generate() };
}

const nothingToLoad = async (): Promise<InsightReport | null> => null;

export function CommandCenter() {
  const { user, organization } = useAccount();
  const filterState = useDashboardFilters();
  const { filters } = filterState;
  const scope = useMemo(() => {
    const rest = { ...filters };
    delete rest.interval;
    return rest;
  }, [filters]);

  const { view, layout, ready, switchTo, save, reset } = useLayouts(ROLE_VIEWS[user.role]);
  const placed = arrange(layout);
  const overview = useResource(getOverview, filters);
  const history = useResource(getHistory, scope);
  const insights = useInsights(scope, ready && placed.some(({ id }) => id === "insights" || id === "actions"));
  const [customizing, setCustomizing] = useState(false);
  const [showAll, setShowAll] = useState(false);
  const [list, setList] = useState<OpenList | null>(null);
  const assistantOpen = useStore(dashboardAssistantStore).open;
  const canEdit = user.role !== "viewer";
  const meta = overview.data?.meta;

  function widget(id: WidgetId) {
    if (id === "insights") return <InsightsPanel resource={insights.resource} generating={insights.generating} onGenerate={insights.generate} />;
    if (id === "actions") return <ActionsPanel resource={insights.resource} generating={insights.generating} />;
    const View = WIDGET_VIEWS[id]!;
    return <View />;
  }

  return (
    <div className="flex gap-5">
      <div className="@container min-w-0 flex-1">
        <PageHeader
          title={`Welcome back, ${user.name.split(" ")[0]}`}
          description={meta ? `${organization.name}, with data up to ${formatDate(meta.asOf)}. Scores come from ${meta.churnSource === FORMULA ? "a simple formula" : "your trained model"}.` : "Here is how your customer base is doing."}
          actions={
            <>
              <Select aria-label="Dashboard view" icon={LayoutDashboard} value={view} onValueChange={switchTo} options={VIEW_OPTIONS} />
              <Button variant="outline" onClick={() => setCustomizing(true)} disabled={!ready}><SlidersHorizontal />Customize</Button>
            </>
          }
        />
        <div className="grid gap-4">
          <FilterBar {...filterState} meta={meta} />
          <Async resource={overview} skeleton={<DashboardSkeleton />}>
            {(data) => !ready ? <DashboardSkeleton /> : (
              <DashboardProvider value={{ filters, scope, overview: data, history, canEdit, openList: setList }}>
                {placed.length ? (
                  <div className="grid gap-4 @3xl:grid-cols-6">
                    {placed.map(({ id, span }, index) => (
                      <div key={id} data-widget={id} className={cn("min-w-0", SPANS[span], !showAll && index >= PHONE_WIDGETS && "@max-3xl:hidden")}>
                        {index < 2 ? widget(id) : <WhenNear height={span === 6 ? "h-96" : "h-80"}>{widget(id)}</WhenNear>}
                      </div>
                    ))}
                    {placed.length > PHONE_WIDGETS && !showAll && <Button variant="outline" className="@3xl:hidden" data-print="hide" onClick={() => setShowAll(true)}>Show {placed.length - PHONE_WIDGETS} more</Button>}
                  </div>
                ) : <Card><EmptyState icon={LayoutDashboard} title="Every widget is hidden" description="Choose which ones to show." action={<Button onClick={() => setCustomizing(true)}>Customize</Button>} /></Card>}
              </DashboardProvider>
            )}
          </Async>
        </div>
      </div>
      {assistantOpen && (
        <aside aria-label="AI Assistant" className="hidden w-80 shrink-0 2xl:block" data-print="hide">
          <Card className="sticky top-[5.25rem] flex h-[calc(100dvh-6.5rem)] flex-col overflow-hidden"><ChatPanel onClose={() => dashboardAssistantStore.set({ open: false })} /></Card>
        </aside>
      )}
      <CustomerListDialog open={list} filters={scope} canEdit={canEdit} onClose={() => setList(null)} />
      <CustomizeSheet open={customizing} onOpenChange={setCustomizing} view={view} layout={layout} onSave={save} onReset={reset} />
    </div>
  );
}
