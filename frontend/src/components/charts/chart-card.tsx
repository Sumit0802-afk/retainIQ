"use client";

import { useRef, useState, type ReactNode } from "react";
import { ChartNoAxesColumn, Download, FileImage, FileSpreadsheet, Table2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Menu, MenuItem } from "@/components/ui/menu";
import { downloadChartImage } from "@/lib/chart-image";
import { downloadCsv } from "@/lib/download";
import { cn } from "@/lib/utils";

export interface ChartTableData {
  columns: string[];
  rows: (string | number)[][];
}

/** The exact figures behind a chart, for a download. */
export interface ChartFile {
  /** Part of the file name, such as "churn-trend". */
  name: string;
  columns: { key: string; label: string }[];
  rows: Record<string, string | number>[];
}

interface ChartCardProps {
  title: string;
  description?: ReactNode;
  /** The same figures as text, for screen readers and exact values. */
  table: ChartTableData;
  action?: ReactNode;
  className?: string;
  /** Adds a menu to download the chart as an image or its figures as CSV. */
  file?: ChartFile;
  /** Makes each table row a button, for people who can't click the chart. */
  onRowSelect?: (index: number) => void;
  children: ReactNode;
}

export function ChartCard({ title, description, table, action, className, file, onRowSelect, children }: ChartCardProps) {
  const body = useRef<HTMLDivElement>(null);
  const [showTable, setShowTable] = useState(false);
  const Icon = showTable ? ChartNoAxesColumn : Table2;
  return (
    <Card className={cn("flex flex-col", className)}>
      <CardHeader
        title={title}
        description={description}
        action={
          <>
            {action}
            {file && (
              <Menu trigger={<Button variant="ghost" size="icon-sm" data-print="hide" aria-label={`Download ${title}`} title="Download"><Download /></Button>}>
                <MenuItem onSelect={() => void downloadChartImage(body.current!, { title, name: file.name, table }).catch(() => toast.error("The image couldn't be made. Try the CSV instead."))}><FileImage />Image (PNG)</MenuItem>
                <MenuItem onSelect={() => downloadCsv(file.name, file.columns, file.rows)}><FileSpreadsheet />Figures (CSV)</MenuItem>
              </Menu>
            )}
            <Button variant="ghost" size="icon-sm" data-print="hide" aria-label={showTable ? `Show ${title} as a chart` : `Show ${title} as a table`} title={showTable ? "Show chart" : "Show table"} onClick={() => setShowTable((v) => !v)}><Icon /></Button>
          </>
        }
      />
      <div ref={body} className="flex min-h-0 flex-1 flex-col justify-end p-5 pt-4">
        {showTable ? (
          <div className="scroll-slim relative max-h-80 flex-1 overflow-auto">
            <table className="tabular w-full text-sm">
              <caption className="sr-only">{title}</caption>
              <thead className="sticky top-0 bg-card text-subtle">
                <tr>{table.columns.map((c, i) => <th key={c} scope="col" className={cn("py-1.5 pr-3 font-medium last:pr-0", i ? "text-right" : "text-left")}>{c}</th>)}</tr>
              </thead>
              <tbody>
                {table.rows.map((row, index) => (
                  <tr key={String(row[0])} className="border-t">{row.map((cell, i) => <td key={i} className={cn("py-1.5 pr-3 last:pr-0", i ? "text-right" : "text-left")}>{!i && onRowSelect ? <button type="button" className="rounded-sm text-left text-primary-text underline-offset-4 hover:underline" onClick={() => onRowSelect(index)}>{cell}</button> : cell}</td>)}</tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : children}
      </div>
    </Card>
  );
}
