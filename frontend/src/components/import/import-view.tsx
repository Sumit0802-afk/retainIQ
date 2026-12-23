"use client";

import { useRef, useState, type DragEvent } from "react";
import Link from "next/link";
import { CircleCheck, CreditCard, Database, Download, LifeBuoy, LoaderCircle, MousePointerClick, TriangleAlert, Upload, Users, type LucideIcon } from "lucide-react";
import { toast } from "sonner";
import { FileCheck } from "@/components/import/file-check";
import { ScoresCard } from "@/components/import/scores-card";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Dialog, DialogBody, DialogFooter } from "@/components/ui/dialog";
import { Async, EmptyState } from "@/components/ui/states";
import { useResource } from "@/hooks/use-resource";
import { formatDate, formatNumber } from "@/lib/format";
import { useAccount } from "@/lib/session";
import { cn } from "@/lib/utils";
import { loadSession } from "@/services/account";
import { isMock } from "@/services/client";
import { deleteImportedData, getImportOverview, previewImport } from "@/services/imports";
import type { ImportKind, ImportOverview, ImportPreview, ImportResult } from "@/types";

const FILES: { kind: ImportKind; title: string; noun: string; description: string; icon: LucideIcon }[] = [
  { kind: "customers", title: "Customers", noun: "customers", description: "Add this first. One row per customer: ID, name, plan, monthly amount, joined date and left date.", icon: Users },
  { kind: "usage", title: "Usage", noun: "rows", description: "How often each customer used your product: customer ID, date and sessions.", icon: MousePointerClick },
  { kind: "payments", title: "Payments", noun: "payments", description: "Every payment and failed try: customer ID, date, amount and status.", icon: CreditCard },
  { kind: "tickets", title: "Support tickets", noun: "tickets", description: "One row per ticket: customer ID and date.", icon: LifeBuoy },
];

function describeResult(kind: ImportKind, { saved, skipped, created, updated }: ImportResult) {
  const done = kind === "customers" ? `${formatNumber(created)} ${created === 1 ? "customer" : "customers"} added and ${formatNumber(updated)} updated.` : `${formatNumber(saved)} ${saved === 1 ? "row" : "rows"} saved.`;
  return skipped ? `${done} ${formatNumber(skipped)} left out.` : done;
}

interface FileCardProps {
  file: (typeof FILES)[number];
  saved: ImportOverview["files"][number];
  /** Why files can't be added here right now. */
  blocked?: string;
  onSaved: () => void;
}

function FileCard({ file: { kind, title, noun, description, icon: Icon }, saved, blocked, onSaved }: FileCardProps) {
  const input = useRef<HTMLInputElement>(null);
  const [chosen, setChosen] = useState<{ file: File; preview: ImportPreview } | null>(null);
  const [reading, setReading] = useState(false);
  const [error, setError] = useState<string>();
  const [dragging, setDragging] = useState(false);

  async function choose(file: File | undefined) {
    if (!file) return;
    setError(undefined);
    setChosen(null);
    setReading(true);
    try {
      setChosen({ file, preview: await previewImport(kind, file, {}) });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "This file couldn't be read. Try again.");
    } finally {
      setReading(false);
    }
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    if (!blocked && !reading) void choose(event.dataTransfer.files[0]);
  }

  return (
    <Card
      onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
      onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false); }}
      onDrop={drop}
      className={cn("transition-colors", dragging && !blocked && "border-primary bg-raised")}
    >
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3 px-5 py-4">
        <Icon className="size-5 shrink-0 text-subtle max-sm:hidden" aria-hidden />
        <div className="min-w-0 flex-1 basis-64">
          <h2 className="text-[1.0625rem] font-semibold leading-snug">{title}{kind !== "customers" && <span className="font-normal text-subtle"> (optional)</span>}</h2>
          <p className="mt-0.5 text-sm text-muted-foreground">{description}</p>
          {saved.rows > 0 && (
            <p className="mt-1.5 flex items-center gap-1.5 text-sm">
              <CircleCheck className="size-4 shrink-0 text-good" aria-hidden />
              <span className="tabular">{formatNumber(saved.rows)} {noun} saved{kind !== "customers" && saved.first && saved.last && `, ${formatDate(saved.first)} to ${formatDate(saved.last)}`}</span>
            </p>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button asChild variant="ghost" size="sm"><a href={`/samples/sample-${kind}.csv`} download><Download />Sample file</a></Button>
          <Button variant={kind === "customers" && !saved.rows ? "primary" : "outline"} disabled={Boolean(blocked) || reading} onClick={() => input.current?.click()} aria-label={`Choose ${title.toLowerCase()} file`}>
            {reading ? <LoaderCircle className="animate-spin" /> : <Upload />}{reading ? "Reading" : "Choose file"}
          </Button>
          <input
            ref={input} type="file" accept=".csv,.tsv,.txt,text/csv" className="hidden" aria-label={`${title} file`} tabIndex={-1}
            onChange={(event) => { void choose(event.target.files?.[0]); event.target.value = ""; }}
          />
        </div>
      </div>
      {blocked && <p className="border-t px-5 py-3 text-sm text-subtle">{blocked}</p>}
      {error && <p role="alert" className="border-t px-5 py-3 text-critical">{error}</p>}
      {chosen && (
        <>
          <p className="border-t px-5 py-3 text-sm"><span className="font-medium">{chosen.file.name}</span> <span className="text-subtle">{formatNumber(chosen.preview.rows)} {chosen.preview.rows === 1 ? "row" : "rows"}. Nothing is saved yet.</span></p>
          <FileCheck
            kind={kind} file={chosen.file} first={chosen.preview} onCancel={() => setChosen(null)}
            onSaved={(result) => { setChosen(null); toast.success(describeResult(kind, result)); onSaved(); }}
          />
        </>
      )}
    </Card>
  );
}

function StartOver({ onDeleted }: { onDeleted: () => void }) {
  const [open, setOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  async function remove() {
    setDeleting(true);
    try {
      await deleteImportedData();
      setOpen(false);
      toast.success("All customer data deleted.");
      onDeleted();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Nothing was deleted. Try again.");
    } finally {
      setDeleting(false);
    }
  }
  return (
    <Card>
      <CardHeader title="Start over" description="Tried the sample files, or added the wrong ones? Delete everything and import again." action={<Button variant="danger" onClick={() => setOpen(true)}>Delete all data</Button>} className="pb-4" />
      <Dialog open={open} onOpenChange={setOpen} title="Delete all customer data?" description="This can't be undone.">
        <DialogBody><p className="text-muted-foreground">Every customer, with their usage, payments, tickets and scores, is deleted. So are your campaigns and trained models. Your account and settings stay.</p></DialogBody>
        <DialogFooter>
          <Button variant="ghost" onClick={() => setOpen(false)}>Keep my data</Button>
          <Button variant="danger" onClick={() => void remove()} disabled={deleting}>{deleting ? "Deleting" : "Delete all data"}</Button>
        </DialogFooter>
      </Dialog>
    </Card>
  );
}

function ImportContent({ overview, refresh }: { overview: ImportOverview; refresh: () => void }) {
  const { user } = useAccount();
  const hasCustomers = overview.files[0].rows > 0;
  // The rest of the website opens once the company has customers.
  const changed = () => { refresh(); void loadSession(); };

  if (overview.isDemo) {
    return <Card><EmptyState icon={Database} title="This is the demo workspace" description="It holds invented customers, so real data can't be added here. Sign out and create your own account to import yours." /></Card>;
  }
  const blocked = user.role === "viewer" ? "Your account can view data but not change it." : overview.training.status === "running" ? "You can add files again when the training is done." : undefined;
  return (
    <div className="grid max-w-5xl gap-4">
      {overview.warnings.map((warning) => (
        <p key={warning} className="flex gap-3 rounded-lg border border-dashed border-border-strong px-4 py-3"><TriangleAlert className="mt-0.5 size-4.5 shrink-0 text-warning" aria-hidden />{warning}</p>
      ))}
      {FILES.map((file) => (
        <FileCard
          key={file.kind} file={file} saved={overview.files.find((f) => f.kind === file.kind)!} onSaved={changed}
          blocked={blocked ?? (file.kind !== "customers" && !hasCustomers ? "Add your customers first. These rows are matched to them." : undefined)}
        />
      ))}
      <ScoresCard overview={overview} canEdit={user.role !== "viewer"} onChange={refresh} />
      {hasCustomers && overview.asOf && (
        <p className="text-sm text-muted-foreground">Your pages show figures as of {formatDate(overview.asOf)}, based on the newest date in your files. <Link href="/dashboard" className="text-primary-text underline-offset-4 hover:underline">Open the dashboard</Link></p>
      )}
      {hasCustomers && user.role === "admin" && !blocked && <StartOver onDeleted={changed} />}
    </div>
  );
}

function LiveImport() {
  const resource = useResource(getImportOverview, undefined);
  // It reloads every few seconds during training, which shouldn't dim the page each time.
  return <Async resource={{ ...resource, refreshing: false }}>{(overview) => <ImportContent overview={overview} refresh={resource.refresh} />}</Async>;
}

export function ImportView() {
  return (
    <>
      <PageHeader title="Import data" description="Add your company's customers from CSV files. Only people in your company can see them." />
      {isMock
        ? <Card><EmptyState icon={Database} title="Importing needs the API" description="You are viewing sample data. Connect the website to the API to add your own customers." /></Card>
        : <LiveImport />}
    </>
  );
}
