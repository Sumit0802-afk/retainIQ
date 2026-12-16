"use client";

import { useState, type ReactNode } from "react";
import { ChartNoAxesColumn, Table2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { cn } from "@/lib/utils";

export interface ChartTableData {
  columns: string[];
  rows: (string | number)[][];
}

interface ChartCardProps {
  title: string;
  description?: ReactNode;
  /** The same figures as text, for screen readers and exact values. */
  table: ChartTableData;
  action?: ReactNode;
  className?: string;
  children: ReactNode;
}

export function ChartCard({ title, description, table, action, className, children }: ChartCardProps) {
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
            <Button variant="ghost" size="icon-sm" data-print="hide" aria-label={showTable ? `Show ${title} as a chart` : `Show ${title} as a table`} title={showTable ? "Show chart" : "Show table"} onClick={() => setShowTable((v) => !v)}><Icon /></Button>
          </>
        }
      />
      <div className="flex min-h-0 flex-1 flex-col justify-end p-5 pt-4">
        {showTable ? (
          <div className="scroll-slim max-h-80 flex-1 overflow-auto">
            <table className="tabular w-full text-sm">
              <caption className="sr-only">{title}</caption>
              <thead className="sticky top-0 bg-card text-subtle">
                <tr>{table.columns.map((c, i) => <th key={c} scope="col" className={cn("py-1.5 pr-3 font-medium last:pr-0", i ? "text-right" : "text-left")}>{c}</th>)}</tr>
              </thead>
              <tbody>
                {table.rows.map((row) => (
                  <tr key={String(row[0])} className="border-t">{row.map((cell, i) => <td key={i} className={cn("py-1.5 pr-3 last:pr-0", i ? "text-right" : "text-left")}>{cell}</td>)}</tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : children}
      </div>
    </Card>
  );
}
