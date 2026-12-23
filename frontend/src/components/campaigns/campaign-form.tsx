"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Controller, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";
import { SEGMENT_NAMES } from "@/components/campaigns/campaign-meta";
import { Button } from "@/components/ui/button";
import { Dialog, DialogBody, DialogFooter } from "@/components/ui/dialog";
import { Field, Input, Textarea } from "@/components/ui/form";
import { Select } from "@/components/ui/select";
import { SliderField } from "@/components/ui/slider";
import { useResource } from "@/hooks/use-resource";
import { formatNumber, isoDay } from "@/lib/format";
import { useAccount } from "@/lib/session";
import { getSegments } from "@/services/analytics";
import { createCampaign } from "@/services/campaigns";
import type { Campaign, SegmentId } from "@/types";

const CHANNELS = ["Email", "In-app", "WhatsApp", "Account manager call"] as const;
const OFFERS = ["Discount", "Plan upgrade trial", "Onboarding session", "No offer"] as const;
const SEGMENT_IDS = Object.keys(SEGMENT_NAMES) as [SegmentId, ...SegmentId[]];
const isoDate = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Choose a date.");

const schema = z
  .object({
    name: z.string().trim().min(3, "Enter a name with at least 3 characters.").max(80, "Keep the name under 80 characters."),
    segment: z.enum(SEGMENT_IDS),
    channel: z.enum(CHANNELS),
    offer: z.enum(OFFERS),
    discountPercent: z.number({ error: "Enter a number from 5 to 50." }).int("Enter a whole number, without a decimal point."),
    holdoutPercent: z.number().min(0).max(30),
    startDate: isoDate,
    endDate: isoDate,
    message: z.string().trim().min(20, "Write at least 20 characters.").max(600, "Keep the message under 600 characters."),
  })
  .refine((v) => v.endDate > v.startDate, { path: ["endDate"], message: "The end date must be after the start date." })
  .refine((v) => v.offer !== "Discount" || (v.discountPercent >= 5 && v.discountPercent <= 50), { path: ["discountPercent"], message: "Enter a number from 5 to 50." });

type CampaignValues = z.infer<typeof schema>;

const toOptions = <T extends string>(values: readonly T[]) => values.map((value) => ({ value, label: value }));

interface CampaignFormProps {
  segment: SegmentId;
  onClose: () => void;
  onCreated: (campaign: Campaign) => void;
}

function CampaignForm({ segment, onClose, onCreated }: CampaignFormProps) {
  const { user } = useAccount();
  const segments = useResource(getSegments, undefined);
  const { control, register, handleSubmit, setError, setValue, formState } = useForm<CampaignValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: "", segment, channel: "Email", offer: "Discount", discountPercent: 15, holdoutPercent: 10, startDate: isoDay(3), endDate: isoDay(33),
      message: "Hi {first_name}, we would like to help {company} get more from your plan.",
    },
  });
  const { errors, isSubmitting } = formState;
  const values = useWatch({ control });
  const audience = segments.data?.find((s) => s.id === values.segment)?.customers;
  const heldOut = Math.round(((audience ?? 0) * (values.holdoutPercent ?? 0)) / 100);

  async function save(input: CampaignValues, status: "draft" | "scheduled") {
    // A draft can wait for new dates. A scheduled campaign can't start in the past.
    if (status === "scheduled" && input.startDate < isoDay()) return setError("startDate", { message: "Choose today or a later date." }, { shouldFocus: true });
    try {
      const campaign = await createCampaign({ ...input, discountPercent: input.offer === "Discount" ? input.discountPercent : 0, status }, user.name);
      toast.success(status === "draft" ? "Draft saved." : "Campaign scheduled.");
      onCreated(campaign);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "The campaign wasn't saved. Try again.");
    }
  }

  return (
    <form onSubmit={handleSubmit((v) => save(v, "scheduled"))} noValidate className="flex min-h-0 flex-1 flex-col">
      <DialogBody className="grid content-start gap-4">
        <Field label="Campaign name" error={errors.name?.message}><Input placeholder="For example, January check-in" {...register("name")} /></Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Controller control={control} name="segment" render={({ field }) => (
            <Field label="Audience" hint={audience === undefined ? "Counting customers" : `${formatNumber(audience)} customers`}>
              <Select value={field.value} onValueChange={field.onChange} options={SEGMENT_IDS.map((id) => ({ value: id, label: SEGMENT_NAMES[id] }))} className="w-full" />
            </Field>
          )} />
          <Controller control={control} name="channel" render={({ field }) => (
            <Field label="Channel"><Select value={field.value} onValueChange={field.onChange} options={toOptions(CHANNELS)} className="w-full" /></Field>
          )} />
          <Controller control={control} name="offer" render={({ field }) => (
            // The discount box goes away with other offers, so a mistake left in it must not block saving.
            <Field label="Offer"><Select value={field.value} onValueChange={(offer) => { field.onChange(offer); if (offer !== "Discount") setValue("discountPercent", 15, { shouldValidate: true }); }} options={toOptions(OFFERS)} className="w-full" /></Field>
          )} />
          {values.offer === "Discount" && (
            <Field label="Discount (%)" error={errors.discountPercent?.message}><Input type="number" min={5} max={50} {...register("discountPercent", { valueAsNumber: true })} /></Field>
          )}
          <Field label="Start date" error={errors.startDate?.message} className="sm:col-start-1"><Input type="date" {...register("startDate")} /></Field>
          <Field label="End date" error={errors.endDate?.message}><Input type="date" {...register("endDate")} /></Field>
        </div>
        <Controller control={control} name="holdoutPercent" render={({ field }) => (
          <SliderField label="Holdout group" value={field.value} min={0} max={30} step={5} format={(v) => `${v}%`} onValueChange={field.onChange}
            hint={field.value === 0 ? "Without a holdout you can't tell whether the campaign made a difference." : `${formatNumber(heldOut)} customers won't be contacted, so you can compare results.`} />
        )} />
        <Field label="Message" error={errors.message?.message} hint="{first_name} and {company} are filled in for each customer."><Textarea rows={5} {...register("message")} /></Field>
      </DialogBody>
      <DialogFooter>
        <Button variant="ghost" onClick={onClose} className="mr-auto">Cancel</Button>
        <Button variant="outline" disabled={isSubmitting} onClick={handleSubmit((v) => save(v, "draft"))}>Save draft</Button>
        <Button type="submit" disabled={isSubmitting}>Schedule campaign</Button>
      </DialogFooter>
    </form>
  );
}

export function CampaignFormDialog({ open, ...form }: CampaignFormProps & { open: boolean }) {
  return (
    <Dialog open={open} onOpenChange={(next) => !next && form.onClose()} title="Create campaign" kind="sheet-right" className="max-w-xl">
      <CampaignForm key={form.segment} {...form} />
    </Dialog>
  );
}
