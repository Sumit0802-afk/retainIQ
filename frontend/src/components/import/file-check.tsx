"use client";

import { useState } from "react";
import { CircleCheck, Download, TriangleAlert } from "lucide-react";
import { toast } from "sonner";
import { DataTable, type Column } from "@/components/tables/data-table";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/form";
import { Select } from "@/components/ui/select";
import { downloadProblems } from "@/lib/download";
import { formatDate, formatNumber } from "@/lib/format";
import { previewImport, saveImport } from "@/services/imports";
import type { ImportChoices, ImportKind, ImportPreview, ImportProblem, ImportResult, Plan } from "@/types";

const NOT_IN_FILE = "::none";
const PLANS = (["Premium", "Business", "Free"] as const).map((value) => ({ value, label: value }));
const DATE_ORDERS = [{ value: "day", label: "Day first, 31/12/2026" }, { value: "month", label: "Month first, 12/31/2026" }] as const;
const SHOWN_PROBLEMS = 20;

const PROBLEM_COLUMNS: Column<ImportProblem>[] = [
  { key: "row", header: "Row", mobile: "title", cell: (p) => <span className="tabular font-medium">Row {formatNumber(p.row)}</span> },
  { key: "column", header: "Column", cell: (p) => p.column || "Not in file" },
  { key: "value", header: "Value", cell: (p) => (p.value ? <span className="break-all">{p.value}</span> : <span className="text-subtle">Empty</span>) },
  { key: "message", header: "Problem", cell: (p) => p.message },
];

const rows = (count: number) => `${formatNumber(count)} ${count === 1 ? "row" : "rows"}`;

interface FileCheckProps {
  kind: ImportKind;
  file: File;
  first: ImportPreview;
  onSaved: (result: ImportResult) => void;
  onCancel: () => void;
}

/** Shows what a chosen file holds, and lets someone correct the columns, dates and plans before saving. */
export function FileCheck({ kind, file, first, onSaved, onCancel }: FileCheckProps) {
  const [preview, setPreview] = useState(first);
  const [choices, setChoices] = useState<ImportChoices>({ mapping: first.mapping });
  const [busy, setBusy] = useState<"checking" | "saving" | null>(null);

  async function change(next: ImportChoices) {
    const previous = choices;
    setChoices(next);
    setBusy("checking");
    try {
      setPreview(await previewImport(kind, file, next));
    } catch (error) {
      setChoices(previous);
      toast.error(error instanceof Error ? error.message : "The file couldn't be checked. Try again.");
    } finally {
      setBusy(null);
    }
  }

  async function save() {
    setBusy("saving");
    try {
      onSaved(await saveImport(kind, file, choices));
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "The file wasn't saved. Try again.");
      setBusy(null);
    }
  }

  const { mapping = {} } = choices;
  const columnOptions = [{ value: NOT_IN_FILE, label: "Not in this file" }, ...preview.columns.map((c) => ({ value: c, label: c }))];
  const ready = preview.missing.length === 0;
  const plans = preview.plans.filter((p) => p.name.toLowerCase() !== p.plan.toLowerCase() || choices.plans?.[p.name]);

  return (
    <div className="border-t" aria-busy={busy !== null}>
      <div className="grid gap-6 px-5 py-5">
        <section>
          <h3 className="font-semibold">Match your columns</h3>
          <p className="mt-0.5 text-sm text-subtle">We matched them by name. Change any that are wrong.</p>
          <div className="mt-4 grid gap-x-5 gap-y-4 sm:grid-cols-2 xl:grid-cols-3">
            {preview.fields.map((f) => {
              const column = mapping[f.key];
              const samples = column ? preview.samples[column] : undefined;
              return (
                <Field
                  key={f.key}
                  label={f.required ? f.label : `${f.label} (optional)`}
                  hint={samples?.length ? `Such as ${samples.join(", ")}` : f.help || undefined}
                  error={f.required && !column ? `Choose a column. ${f.help}` : undefined}
                >
                  <Select
                    value={column ?? NOT_IN_FILE}
                    onValueChange={(v) => void change({ ...choices, mapping: { ...mapping, [f.key]: v === NOT_IN_FILE ? null : v } })}
                    options={columnOptions}
                    className="w-full"
                  />
                </Field>
              );
            })}
          </div>
        </section>

        {ready && preview.dateExample && (
          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <Field label="Date format" hint={`${preview.dateExample.text} is read as ${formatDate(preview.dateExample.date)}.${preview.dateOrderSure ? "" : " Please check that this is right."}`}>
              <Select value={preview.dateOrder} onValueChange={(dateOrder) => void change({ ...choices, dateOrder })} options={DATE_ORDERS} className="w-full" />
            </Field>
          </section>
        )}

        {ready && plans.length > 0 && (
          <section>
            <h3 className="font-semibold">Match your plans</h3>
            <p className="mt-0.5 text-sm text-subtle">RetainIQ groups customers into Premium, Business and Free. Choose where each of your plans belongs.</p>
            <div className="mt-4 grid gap-x-5 gap-y-4 sm:grid-cols-2 xl:grid-cols-3">
              {plans.map((p) => (
                <Field key={p.name} label={p.name} hint={`${formatNumber(p.customers)} ${p.customers === 1 ? "customer" : "customers"}`}>
                  <Select value={p.plan} onValueChange={(plan: Plan) => void change({ ...choices, plans: { ...choices.plans, [p.name]: plan } })} options={PLANS} className="w-full" />
                </Field>
              ))}
            </div>
          </section>
        )}

        {ready && (
          <section aria-live="polite">
            <p className="flex items-start gap-2.5 font-medium">
              {preview.badRows ? <TriangleAlert className="mt-0.5 size-4.5 shrink-0 text-warning" aria-hidden /> : <CircleCheck className="mt-0.5 size-4.5 shrink-0 text-good" aria-hidden />}
              <span>
                {preview.badRows ? `${rows(preview.goodRows)} can be saved, and ${rows(preview.badRows)} will be left out.` : `All ${rows(preview.goodRows)} can be saved.`}
                {kind === "customers" && preview.goodRows > 0 && (
                  <span className="block text-sm font-normal text-muted-foreground">{formatNumber(preview.newCustomers)} new, {formatNumber(preview.updatedCustomers)} already saved and updated.</span>
                )}
                {kind !== "customers" && preview.goodRows > 0 && (
                  <span className="block text-sm font-normal text-muted-foreground">For the customers in this file, these rows replace what is saved between its first and last date.</span>
                )}
              </span>
            </p>
          </section>
        )}
      </div>

      {ready && preview.problems.length > 0 && (
        <section className="border-t pt-4">
          <div className="flex flex-wrap items-center justify-between gap-3 px-5 pb-2">
            <div>
              <h3 className="font-semibold">Rows to fix</h3>
              <p className="mt-0.5 text-sm text-subtle">Fix them in your spreadsheet and upload the file again, or save the good rows now.</p>
            </div>
            <Button variant="outline" size="sm" onClick={() => downloadProblems(kind, preview.problems)}><Download />Download the list</Button>
          </div>
          <DataTable caption="Rows with problems" columns={PROBLEM_COLUMNS} rows={preview.problems.slice(0, SHOWN_PROBLEMS)} rowKey={(p) => `${p.row}-${p.column}-${p.message}`} dense empty={null} />
          {preview.problems.length > SHOWN_PROBLEMS && <p className="border-t px-5 py-3 text-sm text-subtle">Showing the first {SHOWN_PROBLEMS}. The downloaded list has {formatNumber(preview.problems.length)}.</p>}
        </section>
      )}

      <div className="flex flex-wrap items-center justify-end gap-2 border-t px-5 py-3">
        <Button variant="ghost" onClick={onCancel} disabled={busy === "saving"}>Cancel</Button>
        <Button onClick={() => void save()} disabled={busy !== null || !ready || preview.goodRows === 0}>
          {busy === "saving" ? "Saving" : busy === "checking" ? "Checking" : `Save ${rows(preview.goodRows)}`}
        </Button>
      </div>
    </div>
  );
}
