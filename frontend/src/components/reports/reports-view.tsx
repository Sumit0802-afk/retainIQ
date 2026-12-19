"use client";

import { useState } from "react";
import { Download, Printer } from "lucide-react";
import { StatStrip } from "@/components/analytics/stat";
import { ChartCard } from "@/components/charts/chart-card";
import { Bars, LineTrend } from "@/components/charts/charts";
import { PageHeader } from "@/components/layout/page-header";
import { RangeSelect } from "@/components/layout/range-select";
import { ExportDialog } from "@/components/reports/export-dialog";
import { DataTable, Pagination } from "@/components/tables/data-table";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Async } from "@/components/ui/states";
import { TabList, TabPanel, Tabs } from "@/components/ui/tabs";
import { useResource } from "@/hooks/use-resource";
import { formatMetric, formatNumber } from "@/lib/format";
import { getReport } from "@/services/reports";
import type { DateRange, Report, ReportId } from "@/types";

const REPORTS: { value: ReportId; label: string }[] = [
  { value: "analytics", label: "Analytics" }, { value: "churn", label: "Leaving risk" }, { value: "ltv", label: "LTV" }, { value: "revenue", label: "Revenue" },
];
const PAGE_SIZE = 12;

function ReportContent({ report }: { report: Report }) {
  const [page, setPage] = useState(1);
  const [exporting, setExporting] = useState(false);
  const series = [{ key: "value", label: report.chartTitle, color: "var(--chart-1)" }];
  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><h2 className="text-xl font-semibold leading-snug">{report.name}</h2><p className="text-muted-foreground">{report.description} {report.period}.</p></div>
        <div className="flex gap-2" data-print="hide">
          <Button variant="outline" onClick={() => window.print()}><Printer />Print or save PDF</Button>
          <Button onClick={() => setExporting(true)}><Download />Export data</Button>
        </div>
      </div>
      <StatStrip items={report.summary} />
      <ChartCard title={report.chartTitle} table={{ columns: ["Period", "Value"], rows: report.chart.map((p) => [p.label, formatMetric(p.value, report.chartFormat)]) }}>
        {report.id === "revenue"
          ? <LineTrend label={report.chartTitle} data={report.chart} series={series} format={report.chartFormat} fill height={230} />
          : <Bars label={report.chartTitle} data={report.chart} series={series} format={report.chartFormat} height={230} />}
      </ChartCard>
      <Card>
        <CardHeader title="Report data" className="pb-2" />
        <DataTable
          caption={report.name}
          columns={report.columns.map((c, i) => ({ key: c.key, header: c.label, numeric: c.numeric, mobile: i === 0 ? ("title" as const) : undefined, cell: (row: Report["rows"][number]) => { const value = row[c.key]; return typeof value === "number" ? (Number.isInteger(value) ? formatNumber(value) : value.toFixed(1)) : value; } }))}
          rows={report.rows.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)}
          rowKey={(row) => String(row[report.columns[0].key])}
          dense
          empty={null}
        />
        {report.rows.length > PAGE_SIZE && <Pagination page={page} pageSize={PAGE_SIZE} total={report.rows.length} noun="rows" onPageChange={setPage} />}
      </Card>
      <ExportDialog report={report} open={exporting} onClose={() => setExporting(false)} />
    </div>
  );
}

export function ReportsView() {
  const [id, setId] = useState<ReportId>("analytics");
  const [range, setRange] = useState<DateRange>("30d");
  const resource = useResource(getReport, { id, range });
  return (
    <>
      <PageHeader title="Reports" description="Preview a report, then export the data or print it." actions={id === "ltv" ? undefined : <RangeSelect value={range} onValueChange={setRange} />} />
      <Tabs value={id} onValueChange={(v) => setId(v as ReportId)}>
        <div data-print="hide"><TabList items={REPORTS} label="Reports" className="mb-5" /></div>
        <TabPanel value={id}><Async resource={resource}>{(report) => <ReportContent key={`${report.id}-${report.period}`} report={report} />}</Async></TabPanel>
      </Tabs>
    </>
  );
}
