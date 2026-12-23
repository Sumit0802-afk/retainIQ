"use client";

import { useState } from "react";
import { CircleCheck, Info, TriangleAlert } from "lucide-react";
import { ChartCard } from "@/components/charts/chart-card";
import { Bars, Legend, LineTrend, MeterList, type Series } from "@/components/charts/charts";
import { PageHeader } from "@/components/layout/page-header";
import { DataTable, type Column } from "@/components/tables/data-table";
import { Badge, type Tone } from "@/components/ui/badge";
import { Card, CardHeader } from "@/components/ui/card";
import { Async, EmptyState } from "@/components/ui/states";
import { TabList, TabPanel, Tabs } from "@/components/ui/tabs";
import { useResource } from "@/hooks/use-resource";
import { formatCurrency, formatDate, formatNumber, formatPercent } from "@/lib/format";
import { isMock } from "@/services/client";
import { getModels } from "@/services/models";
import type { ModelInfo, ModelMetric, ModelRun } from "@/types";

const EVALUATION: Series[] = [
  { key: "predicted", label: "Predicted", color: "var(--chart-1)" },
  { key: "actual", label: "Actual", color: "var(--chart-2)" },
];
const RUN_TONES: Record<ModelRun["status"], Tone> = { deployed: "good", archived: "neutral", failed: "critical" };
const RUN_LABELS: Record<ModelRun["status"], string> = { deployed: "Deployed", archived: "Archived", failed: "Failed" };

const show = (metric: ModelMetric, value: number) => (metric.format === "currency" ? formatCurrency(value) : value.toFixed(2));

function Metrics({ model }: { model: ModelInfo }) {
  return (
    <Card>
      <CardHeader title="Evaluation metrics" description={`Compared with the baseline: ${model.baselineAlgorithm.toLowerCase()}`} />
      <dl className="grid gap-x-8 px-5 pb-4 pt-2 sm:grid-cols-2">
        {model.metrics.map((m) => {
          const gain = (m.higherIsBetter ? m.value - m.baseline : m.baseline - m.value) / m.baseline;
          return (
            <div key={m.id} className="border-b py-3.5">
              <dt className="font-medium">{m.label}<span className="block text-sm font-normal text-subtle">{m.help}</span></dt>
              <dd className="tabular mt-1 flex flex-wrap items-baseline gap-x-3"><span className="text-[1.625rem] font-semibold leading-tight">{show(m, m.value)}</span><span className="text-sm text-muted-foreground">Baseline {show(m, m.baseline)}, {formatPercent(Math.abs(gain), 0)} {gain >= 0 ? "better" : "worse"}</span></dd>
            </div>
          );
        })}
      </dl>
    </Card>
  );
}

function ModelPanel({ model }: { model: ModelInfo }) {
  const healthy = model.status === "healthy";
  const isChurn = model.id === "churn";
  const facts: [string, string][] = [["Version", model.version], ["Algorithm", model.algorithm], ["Predicts", model.target], ["Data split", model.split], ["Features", String(model.features)], ["Trained", formatDate(model.trainedOn)]];
  const scored = model.runs.filter((r) => r.status !== "failed").reverse().map((r) => ({ label: r.version.split("-")[1], score: r.score }));
  const columns: Column<ModelRun>[] = [
    { key: "version", header: "Version", mobile: "title", cell: (r) => <span className="font-medium">{r.version}</span>, sortValue: (r) => r.version },
    { key: "date", header: "Trained", cell: (r) => formatDate(r.date), sortValue: (r) => r.date },
    { key: "algorithm", header: "Algorithm", cell: (r) => r.algorithm, sortValue: (r) => r.algorithm },
    { key: "rows", header: "Training rows", numeric: true, cell: (r) => formatNumber(r.rows), sortValue: (r) => r.rows },
    { key: "duration", header: "Duration", numeric: true, cell: (r) => (r.durationMinutes < 1 ? "Under 1 min" : `${r.durationMinutes} min`), sortValue: (r) => r.durationMinutes },
    { key: "score", header: model.primaryMetric, numeric: true, cell: (r) => (r.status === "failed" ? <span className="text-subtle">None</span> : r.score.toFixed(2)), sortValue: (r) => r.score },
    { key: "status", header: "Status", cell: (r) => <Badge tone={RUN_TONES[r.status]}>{RUN_LABELS[r.status]}</Badge>, sortValue: (r) => r.status },
  ];
  return (
    <div className="grid gap-4">
      <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <Card>
          <CardHeader title={model.name} action={<Badge tone={healthy ? "good" : "warning"}>{healthy ? <CircleCheck /> : <TriangleAlert />}{healthy ? "Healthy" : "Needs review"}</Badge>} />
          <p className="px-5 pt-2 text-muted-foreground">{model.statusReason}</p>
          <dl className="px-5 pb-3 pt-2">{facts.map(([label, value]) => <div key={label} className="flex justify-between gap-6 border-b py-2.5 last:border-0"><dt className="shrink-0 text-muted-foreground">{label}</dt><dd className="text-right font-medium">{value}</dd></div>)}</dl>
        </Card>
        <Metrics model={model} />
      </div>
      <div className="grid gap-4 lg:grid-cols-2 xl:grid-cols-3">
        <ChartCard title={model.evaluationTitle} description={isChurn ? "The closer the lines, the more you can trust a score" : "Average revenue per customer"} table={{ columns: [isChurn ? "Score" : "Group", "Predicted", "Actual"], rows: model.evaluation.map((e) => [e.label, ...[e.predicted, e.actual].map((v) => (isChurn ? formatPercent(v, 0) : formatCurrency(v)))]) }}>
          {isChurn
            ? <LineTrend label="Predicted and actual leaving" data={model.evaluation} series={[{ ...EVALUATION[0], dashed: true }, EVALUATION[1]]} format="percent" fromZero height={220} />
            : <Bars label="Predicted and actual revenue" data={model.evaluation} series={EVALUATION} format="currency" height={220} />}
          <Legend series={isChurn ? [{ ...EVALUATION[0], dashed: true }, EVALUATION[1]] : EVALUATION} className="mt-3" />
        </ChartCard>
        <ChartCard title={`${model.primaryMetric} by version`} description="Completed training runs" table={{ columns: ["Version", model.primaryMetric], rows: scored.map((s) => [s.label, s.score.toFixed(2)]) }}>
          <Bars label={`${model.primaryMetric} by version`} data={scored} series={[{ key: "score", label: model.primaryMetric, color: "var(--chart-1)" }]} format="decimal" height={248} />
        </ChartCard>
        <Card className="lg:col-span-2 xl:col-span-1">
          <CardHeader title="Most important features" description="Share of the model's total gain" />
          <div className="p-5"><MeterList rows={model.importance.map((f) => ({ label: f.label, value: f.value, display: formatPercent(f.value, 0) }))} /></div>
        </Card>
      </div>
      <Card>
        <CardHeader title="Training history" className="pb-2" />
        <DataTable caption={`Training history for the ${model.name}`} columns={columns} rows={model.runs} rowKey={(r) => r.version} initialSort={{ key: "date", direction: "desc" }} empty={null} />
      </Card>
    </div>
  );
}

export function ModelsView() {
  const [tab, setTab] = useState<ModelInfo["id"]>("churn");
  const resource = useResource(getModels, undefined);
  return (
    <>
      <PageHeader title="Model Monitor" description="Check how well each model performs before you act on its scores." />
      {isMock && (
        <div className="mb-5 flex gap-3 rounded-lg border border-dashed border-border-strong px-4 py-3">
          <Info className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden />
          <p><span className="font-medium">No model has been trained yet.</span> <span className="text-muted-foreground">These placeholder figures show the layout. Connect your evaluation output to replace them.</span></p>
        </div>
      )}
      <Async resource={resource}>
        {(models) => models.length === 0 ? (
          <Card><EmptyState icon={Info} title="No model has been trained yet" description="Leaving risk and LTV scores come from a simple rule-based formula until a trained model is deployed." /></Card>
        ) : (
          <Tabs value={tab} onValueChange={(v) => setTab(v as ModelInfo["id"])}>
            <TabList items={models.map((m) => ({ value: m.id, label: m.name }))} label="Models" className="mb-5" />
            {models.map((m) => <TabPanel key={m.id} value={m.id}><ModelPanel model={m} /></TabPanel>)}
          </Tabs>
        )}
      </Async>
    </>
  );
}
