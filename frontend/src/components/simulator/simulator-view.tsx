"use client";

import { useState } from "react";
import { RotateCcw, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { ChartCard } from "@/components/charts/chart-card";
import { Legend, LineTrend, type Series } from "@/components/charts/charts";
import { PageHeader } from "@/components/layout/page-header";
import { DataTable, type Column } from "@/components/tables/data-table";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Dialog, DialogBody, DialogFooter } from "@/components/ui/dialog";
import { Field, Input } from "@/components/ui/form";
import { Select } from "@/components/ui/select";
import { SliderField } from "@/components/ui/slider";
import { Async, EmptyState } from "@/components/ui/states";
import { useResource } from "@/hooks/use-resource";
import { formatCurrency, formatNumber, formatPercent } from "@/lib/format";
import { useStore } from "@/lib/persistent-store";
import { DEFAULT_INPUTS, simulate } from "@/lib/simulate";
import { scenarioStore } from "@/lib/stores";
import { cn, createId } from "@/lib/utils";
import { getSimulationPools, type SimulationPools } from "@/services/analytics";
import type { Scenario, SimulationInputs, SimulationResult } from "@/types";

const BANDS = [
  { value: "critical", label: "Critical risk only" },
  { value: "high", label: "High risk and above" },
  { value: "medium", label: "Medium risk and above" },
] as const;

const LINES: Series[] = [
  { key: "scenario", label: "With campaign", color: "var(--chart-1)" },
  { key: "baseline", label: "Without campaign", color: "var(--chart-2)", dashed: true },
];

function Inputs({ inputs, onChange }: { inputs: SimulationInputs; onChange: (next: SimulationInputs) => void }) {
  const set = <K extends keyof SimulationInputs>(key: K) => (value: SimulationInputs[K]) => onChange({ ...inputs, [key]: value });
  return (
    <Card className="lg:sticky lg:top-[5.25rem]">
      <CardHeader title="Assumptions" action={<Button variant="ghost" size="sm" onClick={() => onChange(DEFAULT_INPUTS)}><RotateCcw />Reset</Button>} />
      <div className="grid gap-4 p-5 pt-3">
        <Field label="Who to contact"><Select value={inputs.minimumBand} onValueChange={set("minimumBand")} options={BANDS} className="w-full" /></Field>
        <SliderField label="Customers reached" value={inputs.reachPercent} min={10} max={100} step={5} format={(v) => `${v}%`} onValueChange={set("reachPercent")} />
        <SliderField label="Save rate" hint="How much the campaign cuts monthly leaving rate" value={inputs.saveRatePercent} min={0} max={80} step={5} format={(v) => `${v}%`} onValueChange={set("saveRatePercent")} />
        <SliderField label="Discount" value={inputs.discountPercent} min={0} max={50} step={5} format={(v) => `${v}%`} onValueChange={set("discountPercent")} />
        <SliderField label="Discount length" value={inputs.discountMonths} min={1} max={12} format={(v) => (v === 1 ? "1 month" : `${v} months`)} onValueChange={set("discountMonths")} />
        <SliderField label="Cost to contact each customer" value={inputs.costPerCustomer} min={0} max={1000} step={20} format={formatCurrency} onValueChange={set("costPerCustomer")} />
        <SliderField label="Time frame" value={inputs.horizonMonths} min={3} max={24} format={(v) => `${v} months`} onValueChange={set("horizonMonths")} />
      </div>
    </Card>
  );
}

function Outcome({ inputs, result }: { inputs: SimulationInputs; result: SimulationResult }) {
  const positive = result.netSaved > 0;
  const lines: [string, number][] = [["Revenue kept", result.grossSaved], ["Discounts given", -result.discountCost], ["Contact costs", -result.contactCost]];
  return (
    <Card>
      <div className="grid gap-x-8 gap-y-5 p-5 md:grid-cols-2">
        <div aria-live="polite">
          <h2 className="text-muted-foreground">Estimated revenue saved, after costs</h2>
          <p className={cn("mt-1 text-[3rem] font-semibold leading-none tracking-[-0.02em]", positive ? "text-good" : result.netSaved < 0 && "text-critical")}>{positive ? "+" : ""}{formatCurrency(result.netSaved)}</p>
          <p className="mt-3 max-w-[46ch] text-muted-foreground">
            {positive && result.breakEvenMonth
              ? `Over ${inputs.horizonMonths} months. The campaign pays for itself from month ${result.breakEvenMonth} and returns ₹${(result.returnOnSpend ?? 0).toFixed(1)} after costs for every ₹1 spent.`
              : result.netSaved === 0 ? `Over ${inputs.horizonMonths} months. At these settings the campaign changes nothing. Raise the save rate or contact more customers.`
              : `Over ${inputs.horizonMonths} months. At these settings the campaign costs more than it saves. Try a smaller discount or a higher-risk group.`}
          </p>
        </div>
        <dl className="self-center">
          {lines.map(([label, value]) => <div key={label} className="flex justify-between gap-4 border-b py-2"><dt className="text-muted-foreground">{label}</dt><dd className="tabular font-medium">{formatCurrency(value)}</dd></div>)}
          <div className="flex justify-between gap-4 pt-2 font-semibold"><dt>Net saved</dt><dd className="tabular">{formatCurrency(result.netSaved)}</dd></div>
        </dl>
      </div>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 border-t px-5 py-4 sm:grid-cols-4">
        {[
          ["In the group", `${formatNumber(result.pool.customers)} paying`], ["Reached", formatNumber(result.reached)],
          ["Still here because of it", formatNumber(result.retained)], ["Monthly leaving rate assumed", formatPercent(result.pool.monthlyChurn, 0)],
        ].map(([label, value]) => <div key={label}><dt className="text-sm text-subtle">{label}</dt><dd className="tabular text-lg font-semibold">{value}</dd></div>)}
      </dl>
    </Card>
  );
}

interface ScenarioRow extends Scenario {
  result: SimulationResult;
}

function SimulatorContent({ pools }: { pools: SimulationPools }) {
  const scenarios = useStore(scenarioStore);
  const [inputs, setInputs] = useState(DEFAULT_INPUTS);
  const [saving, setSaving] = useState(false);
  const [name, setName] = useState("");
  const [error, setError] = useState<string>();
  const result = simulate(pools[inputs.minimumBand], inputs);
  const rows: ScenarioRow[] = scenarios.map((s) => ({ ...s, result: simulate(pools[s.inputs.minimumBand], s.inputs) }));
  const best = rows.length > 1 ? Math.max(...rows.map((r) => r.result.netSaved)) : null;

  function save() {
    const trimmed = name.trim();
    if (!trimmed) return setError("Enter a name.");
    if (scenarios.some((s) => s.name.toLowerCase() === trimmed.toLowerCase())) return setError("You already have a scenario with this name.");
    scenarioStore.set((list) => [...list, { id: createId("scn"), name: trimmed, inputs }]);
    toast.success("Scenario saved.");
    setSaving(false);
  }

  const columns: Column<ScenarioRow>[] = [
    { key: "name", header: "Scenario", mobile: "title", className: "min-w-52", sortValue: (s) => s.name, cell: (s) => (
      <button type="button" onClick={() => { setInputs(s.inputs); window.scrollTo({ top: 0, behavior: "smooth" }); }} className="rounded-sm text-left underline-offset-4 hover:underline">
        <span className="font-medium">{s.name}</span>
        <span className="block text-sm text-subtle">{BANDS.find((b) => b.value === s.inputs.minimumBand)?.label}, {s.inputs.discountPercent}% off for {s.inputs.discountMonths} months</span>
      </button>
    ) },
    { key: "reached", header: "Reached", numeric: true, className: "hidden @3xl:table-cell", sortValue: (s) => s.result.reached, cell: (s) => formatNumber(s.result.reached) },
    { key: "save", header: "Save rate", numeric: true, className: "hidden @3xl:table-cell", sortValue: (s) => s.inputs.saveRatePercent, cell: (s) => `${s.inputs.saveRatePercent}%` },
    { key: "cost", header: "Total cost", numeric: true, sortValue: (s) => s.result.discountCost + s.result.contactCost, cell: (s) => formatCurrency(s.result.discountCost + s.result.contactCost) },
    { key: "net", header: "Net saved", numeric: true, sortValue: (s) => s.result.netSaved, cell: (s) => <span className={cn("font-semibold", s.result.netSaved < 0 && "text-critical")}>{formatCurrency(s.result.netSaved)}{s.result.netSaved === best && <span className="block text-sm font-normal text-good">Highest</span>}</span> },
    { key: "break", header: "Pays back", numeric: true, sortValue: (s) => s.result.breakEvenMonth ?? 99, cell: (s) => (s.result.breakEvenMonth ? `Month ${s.result.breakEvenMonth}` : "Never") },
    { key: "action", header: "Delete", mobile: "action", cell: (s) => <Button variant="ghost" size="icon-sm" aria-label={`Delete scenario ${s.name}`} onClick={() => { const previous = scenarioStore.get(); scenarioStore.set((list) => list.filter((x) => x.id !== s.id)); toast("Scenario deleted.", { action: { label: "Undo", onClick: () => scenarioStore.set(previous) } }); }}><Trash2 /></Button> },
  ];

  return (
    <>
      <PageHeader title="Revenue Simulator" description="Change the assumptions to see what a retention campaign could be worth." actions={<Button onClick={() => { setName(""); setError(undefined); setSaving(true); }}>Save scenario</Button>} />
      <div className="grid items-start gap-4 lg:grid-cols-[20rem_minmax(0,1fr)]">
        <Inputs inputs={inputs} onChange={setInputs} />
        <div className="grid gap-4">
          <Outcome inputs={inputs} result={result} />
          <ChartCard title="Monthly revenue from this group" description="Discounts are taken off while they last" action={<Legend series={LINES} className="hidden md:flex" />} table={{ columns: ["Month", "With campaign", "Without campaign"], rows: result.months.map((m) => [m.label, formatCurrency(m.scenario), formatCurrency(m.baseline)]) }}>
            <LineTrend label="Monthly revenue with and without the campaign" data={result.months} series={LINES} format="currency" fromZero height={260} />
            <Legend series={LINES} className="mt-3 md:hidden" />
          </ChartCard>
          <Card>
            <CardHeader title="Compare scenarios" description="Select a name to load its assumptions" className="pb-2" />
            <DataTable caption="Saved scenarios" columns={columns} rows={rows} rowKey={(s) => s.id} empty={<EmptyState title="No saved scenarios" description="Set your assumptions, then save them to compare." />} />
          </Card>
        </div>
      </div>
      <Dialog open={saving} onOpenChange={setSaving} title="Save scenario">
        <form noValidate onSubmit={(e) => { e.preventDefault(); save(); }}>
          <DialogBody><Field label="Scenario name" error={error}><Input autoFocus maxLength={60} value={name} onChange={(e) => { setName(e.target.value); setError(undefined); }} placeholder="For example, Q1 plan" /></Field></DialogBody>
          <DialogFooter><Button variant="ghost" onClick={() => setSaving(false)}>Cancel</Button><Button type="submit">Save scenario</Button></DialogFooter>
        </form>
      </Dialog>
    </>
  );
}

export function SimulatorView() {
  const resource = useResource(getSimulationPools, undefined);
  return <Async resource={resource}>{(pools) => <SimulatorContent pools={pools} />}</Async>;
}
