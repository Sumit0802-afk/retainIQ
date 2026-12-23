import type { MetricFormat } from "@/types";

const integer = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

export const formatNumber = (value: number) => integer.format(Math.round(value));

/** Compact rupees in Indian units: ₹4,250, ₹3.2L, ₹1.45Cr. */
export function formatCurrency(value: number) {
  const size = Math.abs(value);
  const sign = value <= -0.5 ? "-" : "";
  if (size >= 1e7) return `${sign}₹${(size / 1e7).toFixed(2)}Cr`;
  if (size >= 1e5) return `${sign}₹${(size / 1e5).toFixed(1)}L`;
  return `${sign}₹${integer.format(Math.round(size))}`;
}

export const formatPercent = (ratio: number, digits = 1) => `${(ratio * 100).toFixed(digits)}%`;

export function formatMetric(value: number, format: MetricFormat) {
  if (format === "currency") return formatCurrency(value);
  if (format === "percent") return formatPercent(value);
  if (format === "decimal") return value.toFixed(2);
  return formatNumber(value);
}

/** A calendar day in the reader's own time zone, as YYYY-MM-DD. */
export function isoDay(daysFromNow = 0) {
  const now = new Date();
  const day = new Date(now.getFullYear(), now.getMonth(), now.getDate() + daysFromNow);
  return [day.getFullYear(), String(day.getMonth() + 1).padStart(2, "0"), String(day.getDate()).padStart(2, "0")].join("-");
}

/** Short axis labels. */
export function formatAxis(value: number, format: MetricFormat) {
  if (format === "percent") return `${+(value * 100).toFixed(1)}%`;
  if (format === "decimal") return value.toFixed(1);
  const prefix = `${value < 0 ? "-" : ""}${format === "currency" ? "₹" : ""}`;
  const size = Math.abs(value);
  if (size >= 1e7) return `${prefix}${+(size / 1e7).toFixed(1)}Cr`;
  if (size >= 1e5) return `${prefix}${+(size / 1e5).toFixed(1)}L`;
  if (size >= 1e3) return `${prefix}${+(size / 1e3).toFixed(1)}K`;
  return `${prefix}${+size.toFixed(1)}`;
}

const dateFormat = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
export const formatDate = (iso: string) => dateFormat.format(new Date(`${iso}T00:00:00Z`)).replace("Sept", "Sep");
