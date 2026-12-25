import { isMock } from "@/services/client";
import type { ImportProblem, Report } from "@/types";

function save(name: string, type: string, content: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function csvCell(value: string | number) {
  let text = String(value);
  // Stop spreadsheets from running text cells as formulas.
  // Spaces, line breaks and the wide signs of Asian keyboards don't stop them, so those count too.
  if (typeof value === "string" && /^[\s\u0000-\u001f\u200b\ufeff]*[=+\-@\uff1d\uff0b\uff0d\uff20|]|^[\t\r\n]/.test(text)) text = `'${text}`;
  return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

export function toCsv(columns: { key: string; label: string }[], rows: Record<string, string | number>[]) {
  const lines = [columns.map((c) => csvCell(c.label)), ...rows.map((row) => columns.map((c) => csvCell(row[c.key] ?? "")))];
  // The byte order mark makes Excel read the file as UTF-8.
  return `﻿${lines.map((line) => line.join(",")).join("\r\n")}`;
}

export const downloadCsv = (name: string, columns: { key: string; label: string }[], rows: Record<string, string | number>[]) =>
  save(`retainiq-${name}.csv`, "text/csv;charset=utf-8", toCsv(columns, rows));

export function downloadReport(report: Report, format: "csv" | "json", keys: string[]) {
  const columns = report.columns.filter((c) => keys.includes(c.key));
  const name = `retainiq-${isMock ? "sample-" : ""}${report.id}-report.${format}`;
  if (format === "csv") return save(name, "text/csv;charset=utf-8", toCsv(columns, report.rows));
  const rows = report.rows.map((row) => Object.fromEntries(columns.map((c) => [c.key, row[c.key]])));
  save(name, "application/json", JSON.stringify({ report: report.name, period: report.period, sampleData: isMock, rows }, null, 2));
}

/** The rows an import left out, to fix in a spreadsheet. */
export function downloadProblems(kind: string, problems: ImportProblem[]) {
  const columns = [{ key: "row", label: "Row" }, { key: "column", label: "Column" }, { key: "value", label: "Value" }, { key: "message", label: "Problem" }];
  save(`retainiq-${kind}-problems.csv`, "text/csv;charset=utf-8", toCsv(columns, problems.map((p) => ({ ...p }))));
}
