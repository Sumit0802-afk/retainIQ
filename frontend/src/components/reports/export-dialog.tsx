"use client";

import { useState } from "react";
import { Check } from "lucide-react";
import { Checkbox } from "radix-ui";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogBody, DialogFooter } from "@/components/ui/dialog";
import { Segmented } from "@/components/ui/tabs";
import { downloadReport } from "@/lib/download";
import { formatNumber } from "@/lib/format";
import { isMock } from "@/services/client";
import { noteExport } from "@/services/reports";
import type { Report } from "@/types";

function ExportForm({ report, onClose }: { report: Report; onClose: () => void }) {
  const [format, setFormat] = useState<"csv" | "json">("csv");
  const [keys, setKeys] = useState(report.columns.map((c) => c.key));

  function download() {
    downloadReport(report, format, keys);
    void noteExport(report, format);
    toast.success(`${report.name} downloaded.`);
    onClose();
  }

  return (
    <>
      <DialogBody className="grid gap-5">
        <div className="flex items-center justify-between gap-4"><span className="font-medium">File type</span><Segmented label="File type" value={format} onValueChange={setFormat} options={[{ value: "csv", label: "CSV for Excel" }, { value: "json", label: "JSON" }]} /></div>
        <fieldset>
          <legend className="mb-2 font-medium">Columns</legend>
          <div className="grid gap-1 sm:grid-cols-2">
            {report.columns.map((c) => (
              <label key={c.key} className="flex cursor-pointer items-center gap-2.5 rounded-md py-1.5">
                <Checkbox.Root checked={keys.includes(c.key)} onCheckedChange={(on) => setKeys((list) => (on ? [...list, c.key] : list.filter((k) => k !== c.key)))} className="flex size-4.5 shrink-0 items-center justify-center rounded border border-border-strong data-[state=checked]:border-primary-solid data-[state=checked]:bg-primary-solid">
                  <Checkbox.Indicator><Check className="size-3.5 text-white" strokeWidth={3} /></Checkbox.Indicator>
                </Checkbox.Root>
                {c.label}
              </label>
            ))}
          </div>
        </fieldset>
        <p className="text-sm text-subtle">{formatNumber(report.rows.length)} rows{isMock ? " of sample data" : ""}.</p>
      </DialogBody>
      <DialogFooter><Button variant="ghost" onClick={onClose}>Cancel</Button><Button disabled={keys.length === 0} onClick={download}>Download</Button></DialogFooter>
    </>
  );
}

export function ExportDialog({ report, open, onClose }: { report: Report; open: boolean; onClose: () => void }) {
  return <Dialog open={open} onOpenChange={(next) => !next && onClose()} title={`Export ${report.name.toLowerCase().replace("ltv", "LTV")}`} description={report.period}><ExportForm report={report} onClose={onClose} /></Dialog>;
}
