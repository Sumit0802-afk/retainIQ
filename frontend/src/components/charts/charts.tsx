"use client";

import { Area, AreaChart, Bar, BarChart, Brush, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useRef, type ReactNode } from "react";
import { formatAxis, formatMetric } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { MetricFormat } from "@/types";

export interface Series {
  key: string;
  label: string;
  color: string;
  dashed?: boolean;
}

const axis = { tickLine: false, axisLine: false, tick: { fill: "var(--subtle)", fontSize: 13 } } as const;
const grid = <CartesianGrid vertical={false} stroke="var(--border)" />;

interface TooltipEntry {
  dataKey?: unknown;
  value?: unknown;
  payload?: Record<string, unknown>;
}

function ChartTooltip({ active, payload, label, series, format, labelKey }: { active?: boolean; payload?: readonly TooltipEntry[]; label?: ReactNode; series: Series[]; format: MetricFormat; labelKey?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-border-strong bg-card px-3 py-2 text-sm shadow-float">
      <p className="mb-1 text-subtle">{labelKey ? String(payload[0].payload?.[labelKey] ?? label) : label}</p>
      {series.map((s) => {
        const entry = payload.find((p) => p.dataKey === s.key);
        if (!entry || entry.value === null || entry.value === undefined) return null;
        return (
          <p key={s.key} className="flex items-center gap-2">
            <span className="size-2 rounded-xs" style={{ background: s.color }} aria-hidden />
            <span className="tabular font-semibold">{formatMetric(Number(entry.value), format)}</span>
            <span className="text-muted-foreground">{s.label}</span>
          </p>
        );
      })}
    </div>
  );
}

export function Legend({ series, className }: { series: Pick<Series, "label" | "color" | "dashed">[]; className?: string }) {
  return (
    <ul className={cn("flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted-foreground", className)}>
      {series.map((s) => (
        <li key={s.label} data-legend={s.color} className="flex items-center gap-1.5">
          <span aria-hidden className={s.dashed ? "w-3.5 border-t-2 border-dashed" : "size-2.5 rounded-xs"} style={s.dashed ? { borderColor: s.color } : { background: s.color }} />
          {s.label}
        </li>
      ))}
    </ul>
  );
}

function Frame({ label, height, interactive, children }: { label: string; height: number; interactive?: boolean; children: ReactNode }) {
  return (
    <div role={interactive ? "group" : "img"} aria-label={label} style={{ height }} className={cn("min-w-0", interactive && "[&_.recharts-surface]:cursor-pointer")}>
      <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 400, height }}>{children}</ResponsiveContainer>
    </div>
  );
}

interface ChartProps {
  label: string;
  data: object[];
  series: Series[];
  format: MetricFormat;
  height?: number;
  /** Field to show as the tooltip heading, when it differs from the axis label. */
  tooltipKey?: string;
  /** Called with the position in `data` when a point or bar is clicked. */
  onSelect?: (index: number) => void;
  /** Adds a strip under the chart that zooms in on part of it. */
  zoom?: boolean;
}

/** Fewer points than this are easy to read without zooming. */
export const ZOOM_FROM = 10;

/** The zoom strip, and clicks that still find the right point while zoomed in. */
function useInteraction({ data, onSelect, zoom }: Pick<ChartProps, "data" | "onSelect" | "zoom">) {
  const first = useRef(0);
  const key = `${data.length}:${JSON.stringify(data[0] ?? null)}`;
  const strip = zoom && data.length >= ZOOM_FROM ? (
    <Brush key={key} dataKey="label" height={18} travellerWidth={8} stroke="var(--border-strong)" fill="var(--background)" tickFormatter={() => ""} ariaLabel="Zoom: move the ends to choose a part of the chart" onChange={({ startIndex }) => { first.current = startIndex ?? 0; }} />
  ) : null;
  const onClick = onSelect && ((state: { activeTooltipIndex?: unknown }) => {
    const shown = state.activeTooltipIndex;
    if (shown === null || shown === undefined || shown === "") return;
    const index = Number(shown) + (strip ? first.current : 0);
    if (Number.isInteger(index) && index >= 0 && index < data.length) onSelect(index);
  });
  return { strip, onClick };
}

export function LineTrend({ label, data, series, format, height = 240, tooltipKey, fill, fromZero, banded, onSelect, zoom }: ChartProps & { fill?: boolean; fromZero?: boolean; /** Centres points under the bars of a chart above. */ banded?: boolean }) {
  const { strip, onClick } = useInteraction({ data, onSelect, zoom });
  const domain: [number | "auto", "auto"] = [fromZero ? 0 : "auto", "auto"];
  const axes = (
    <>
      {grid}
      <XAxis dataKey="label" {...axis} tickMargin={8} minTickGap={banded ? 4 : 16} scale={banded ? "band" : "auto"} />
      <YAxis {...axis} width={52} domain={domain} tickCount={5} tickFormatter={(v: number) => formatAxis(v, format)} />
      <Tooltip cursor={{ stroke: "var(--border-strong)" }} content={(props) => <ChartTooltip active={props.active} payload={props.payload} label={props.label} series={series} format={format} labelKey={tooltipKey} />} />
      {strip}
    </>
  );
  const margin = { top: 8, right: banded ? 4 : 12, bottom: 0, left: 0 };
  const dot = { r: 4, stroke: "var(--card)", strokeWidth: 2 };
  // A single point has no line to show where it is.
  const markers = data.length < 3;
  return (
    <Frame label={label} height={height} interactive={Boolean(onSelect)}>
      {fill ? (
        <AreaChart data={data} margin={margin} onClick={onClick}>
          {axes}
          {series.map((s) => <Area key={s.key} type="linear" dataKey={s.key} stroke={s.color} strokeWidth={2} fill={s.color} fillOpacity={0.1} dot={markers} activeDot={dot} isAnimationActive={false} />)}
        </AreaChart>
      ) : (
        <LineChart data={data} margin={margin} onClick={onClick}>
          {axes}
          {series.map((s) => <Line key={s.key} type="linear" dataKey={s.key} stroke={s.color} strokeWidth={2} strokeDasharray={s.dashed ? "5 4" : undefined} dot={markers} activeDot={dot} isAnimationActive={false} />)}
        </LineChart>
      )}
    </Frame>
  );
}

export function Bars({ label, data, series, format, height = 240, tooltipKey, colors, stacked, onSelect, zoom }: ChartProps & { colors?: string[]; stacked?: boolean }) {
  const { strip, onClick } = useInteraction({ data, onSelect, zoom });
  return (
    <Frame label={label} height={height} interactive={Boolean(onSelect)}>
      <BarChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }} barGap={2} onClick={onClick}>
        {grid}
        <XAxis dataKey="label" {...axis} tickMargin={8} minTickGap={4} />
        <YAxis {...axis} width={52} tickCount={5} allowDecimals={format !== "number"} tickFormatter={(v: number) => formatAxis(v, format)} />
        <Tooltip cursor={{ fill: "var(--raised)", opacity: 0.5 }} content={(props) => <ChartTooltip active={props.active} payload={props.payload} label={props.label} series={series} format={format} labelKey={tooltipKey} />} />
        {series.map((s, index) => (
          <Bar key={s.key} dataKey={s.key} fill={s.color} maxBarSize={30} stackId={stacked ? "all" : undefined} stroke={stacked ? "var(--card)" : undefined} strokeWidth={stacked ? 1 : 0} radius={!stacked || index === series.length - 1 ? [4, 4, 0, 0] : 0} isAnimationActive={false}>
            {colors && data.map((_, i) => <Cell key={i} fill={colors[i]} />)}
          </Bar>
        ))}
        {strip}
      </BarChart>
    </Frame>
  );
}

interface DonutProps {
  label: string;
  data: { label: string; value: number; color: string }[];
  centerValue: string;
  centerLabel: string;
  onSelect?: (index: number) => void;
}

export function Donut({ label, data, centerValue, centerLabel, onSelect }: DonutProps) {
  return (
    <div className="relative mx-auto w-44">
      <Frame label={label} height={176} interactive={Boolean(onSelect)}>
        <PieChart>
          <Tooltip
            content={({ active, payload }) => active && payload?.length ? (
              <div className="rounded-lg border border-border-strong bg-card px-3 py-1.5 text-sm shadow-float">
                <span className="tabular font-semibold">{formatMetric(Number(payload[0].value), "number")}</span> <span className="text-muted-foreground">{payload[0].name}</span>
              </div>
            ) : null}
            wrapperStyle={{ zIndex: 10 }}
          />
          <Pie data={data} dataKey="value" nameKey="label" innerRadius={62} outerRadius={84} startAngle={90} endAngle={-270} stroke="var(--card)" strokeWidth={2} isAnimationActive={false} onClick={onSelect && ((_, index) => onSelect(index))}>
            {data.map((d) => <Cell key={d.label} fill={d.color} />)}
          </Pie>
        </PieChart>
      </Frame>
      <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-2xl font-semibold leading-tight">{centerValue}</span>
        <span className="text-sm text-subtle">{centerLabel}</span>
      </div>
    </div>
  );
}

/** A decorative trend line. The figure beside it carries the value. */
export function Sparkline({ values, color, className }: { values: number[]; color: string; className?: string }) {
  const min = Math.min(...values);
  const range = Math.max(...values) - min || 1;
  const points = values.map((v, i) => `${((i / (values.length - 1)) * 100).toFixed(2)},${(27 - ((v - min) / range) * 24).toFixed(2)}`);
  return (
    <svg viewBox="0 0 100 30" preserveAspectRatio="none" className={cn("h-10 w-full", className)} aria-hidden>
      <polygon points={`0,30 ${points.join(" ")} 100,30`} fill={color} opacity={0.12} />
      <polyline points={points.join(" ")} fill="none" stroke={color} strokeWidth={1.75} vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
    </svg>
  );
}

interface MeterRow {
  label: string;
  value: number;
  display: string;
  detail?: string;
  color?: string;
}

/** Horizontal bars for ranked values with long labels. */
export function MeterList({ rows, max }: { rows: MeterRow[]; max?: number }) {
  const top = max ?? (Math.max(...rows.map((r) => r.value)) || 1);
  return (
    <ul className="grid gap-3.5">
      {rows.map((row) => (
        <li key={row.label}>
          <div className="flex items-baseline justify-between gap-3">
            <span className="min-w-0">{row.label}{row.detail && <span className="ml-2 text-sm text-subtle">{row.detail}</span>}</span>
            <span className="tabular shrink-0 font-semibold">{row.display}</span>
          </div>
          <div className="mt-1.5 h-2 rounded-full bg-raised"><div className="h-full rounded-full" style={{ width: `${Math.max(1, (row.value / top) * 100)}%`, background: row.color ?? "var(--chart-1)" }} /></div>
        </li>
      ))}
    </ul>
  );
}
