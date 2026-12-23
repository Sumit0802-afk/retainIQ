"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { CircleCheck, Info, LoaderCircle } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { formatDate } from "@/lib/format";
import { trainModels } from "@/services/imports";
import type { ImportOverview } from "@/types";

const POLL_MS = 2000;

/** Says where the scores come from, and trains the models on the company's own data. */
export function ScoresCard({ overview, canEdit, onChange }: { overview: ImportOverview; canEdit: boolean; onChange: () => void }) {
  const { training, churnModel, ltvModel } = overview;
  const [starting, setStarting] = useState(false);
  const running = training.status === "running";
  const hasCustomers = overview.files[0].rows > 0;

  // `overview` is new after every reload, so this asks again until the training is done.
  useEffect(() => {
    if (!running) return;
    const timer = setTimeout(onChange, POLL_MS);
    return () => clearTimeout(timer);
  }, [running, overview, onChange]);

  async function start() {
    setStarting(true);
    try {
      await trainModels();
      onChange();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Training didn't start. Try again.");
    } finally {
      setStarting(false);
    }
  }

  const sources = [{ label: "Leaving risk", model: churnModel }, { label: "LTV", model: ltvModel }];
  return (
    <Card>
      <CardHeader
        title="Scores"
        description="Train a model on your own history, so scores follow what your customers really did."
        action={canEdit && <Button onClick={() => void start()} disabled={!hasCustomers || running || starting}>{running && <LoaderCircle className="animate-spin" />}{running ? "Training" : "Train the model"}</Button>}
      />
      <dl className="px-5 pb-3 pt-2">
        {sources.map(({ label, model }) => (
          <div key={label} className="flex justify-between gap-6 border-b py-2.5 last:border-0">
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="text-right font-medium">{model ? `Model trained on ${formatDate(model.trainedOn)}` : "Simple formula"}</dd>
          </div>
        ))}
      </dl>
      <div aria-live="polite">
        {running && <p className="border-t px-5 py-3 text-muted-foreground">Training on your data. This usually takes under a minute, and you can leave this page.</p>}
        {training.status === "failed" && <p className="border-t px-5 py-3 text-critical">Training stopped because of an error, and your scores stay as they were.{training.error && <span className="mt-1 block break-words text-sm text-muted-foreground">Reason: {training.error}</span>}</p>}
        {training.status === "done" && (
          <ul className="grid gap-2.5 border-t px-5 py-3.5">
            {training.results.map((r) => (
              <li key={r.id} className="flex gap-2.5">
                {r.status === "deployed" ? <CircleCheck className="mt-0.5 size-4.5 shrink-0 text-good" aria-hidden /> : <Info className="mt-0.5 size-4.5 shrink-0 text-accent" aria-hidden />}
                <p><span className="font-medium">{r.name}:</span> <span className="text-muted-foreground">{r.message}</span></p>
              </li>
            ))}
            {training.results.some((r) => r.status === "deployed") && <li><Button asChild variant="link"><Link href="/models">Open Model Monitor</Link></Button></li>}
          </ul>
        )}
      </div>
    </Card>
  );
}
