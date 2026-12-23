"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Dialog, DialogBody, DialogFooter } from "@/components/ui/dialog";
import { Field, Textarea } from "@/components/ui/form";
import { Select } from "@/components/ui/select";
import { isMock } from "@/services/client";
import { sendOffer } from "@/services/campaigns";
import type { Customer } from "@/types";

const OFFERS = ["10% off for 3 months", "20% off for 3 months", "One free month", "Setup session with a specialist"] as const;

const schema = z.object({
  offer: z.enum(OFFERS),
  message: z.string().trim().min(20, "Write at least 20 characters.").max(400, "Keep the message under 400 characters."),
});

type OfferValues = z.infer<typeof schema>;

function suggestOffer(customer: Customer): (typeof OFFERS)[number] {
  const main = customer.riskDrivers[0]?.label;
  if (customer.mrr === 0 || main === "Support tickets") return "Setup session with a specialist";
  return customer.riskBand === "critical" ? "20% off for 3 months" : "10% off for 3 months";
}

function OfferForm({ customer, onClose }: { customer: Customer; onClose: () => void }) {
  const { control, register, handleSubmit, formState } = useForm<OfferValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      offer: suggestOffer(customer),
      message: `Hi ${customer.name.split(" ")[0]}, we would like to help ${customer.company} get more from RetainIQ. Reply to this message and we will set up the offer for you.`,
    },
  });

  async function onSubmit(values: OfferValues) {
    try {
      await sendOffer({ customerId: customer.id, ...values });
      toast.success(isMock ? `Sample offer recorded for ${customer.name}. Nothing was sent.` : `Offer recorded for ${customer.name}. Sending isn't built yet, so nothing was sent.`);
      onClose();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "The offer wasn't sent. Try again.");
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="flex min-h-0 flex-1 flex-col">
      <DialogBody className="grid gap-4">
        <Controller control={control} name="offer" render={({ field }) => (
          <Field label="Offer" hint={`Suggested because the main risk factor is ${customer.riskDrivers[0]?.label.toLowerCase()}.`}>
            <Select value={field.value} onValueChange={field.onChange} options={OFFERS.map((o) => ({ value: o, label: o }))} className="w-full" />
          </Field>
        )} />
        <Field label="Message" error={formState.errors.message?.message}><Textarea rows={5} {...register("message")} /></Field>
      </DialogBody>
      <DialogFooter>
        <Button variant="ghost" onClick={onClose}>Cancel</Button>
        <Button type="submit" disabled={formState.isSubmitting}>{formState.isSubmitting ? "Sending" : "Send offer"}</Button>
      </DialogFooter>
    </form>
  );
}

export function OfferDialog({ customer, onClose }: { customer: Customer | null; onClose: () => void }) {
  return (
    <Dialog open={customer !== null} onOpenChange={(open) => !open && onClose()} title={customer ? `Offer for ${customer.name}` : "Offer"} description={customer ? `${customer.company}, ${customer.plan} plan` : undefined}>
      {customer && <OfferForm customer={customer} onClose={onClose} />}
    </Dialog>
  );
}
