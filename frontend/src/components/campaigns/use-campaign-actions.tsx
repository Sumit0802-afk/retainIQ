"use client";

import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogFooter } from "@/components/ui/dialog";
import { isoDay } from "@/lib/format";
import { deleteCampaign, setCampaignStatus } from "@/services/campaigns";
import type { Campaign, CampaignStatus } from "@/types";

/** The next step a campaign can take, by status. */
export const NEXT_STEP: Partial<Record<CampaignStatus, { label: string; status: CampaignStatus; done: string }>> = {
  draft: { label: "Schedule", status: "scheduled", done: "Campaign scheduled." },
  scheduled: { label: "Move to drafts", status: "draft", done: "Campaign moved to drafts." },
  active: { label: "Pause", status: "paused", done: "Campaign paused." },
  paused: { label: "Resume", status: "active", done: "Campaign resumed." },
};

/** Status changes and confirmed deletion, shared by the list and the detail page. */
export function useCampaignActions({ onChanged, onDeleted }: { onChanged: () => void; onDeleted: () => void }) {
  const [deleting, setDeleting] = useState<Campaign | null>(null);

  async function advance(campaign: Campaign) {
    const step = NEXT_STEP[campaign.status];
    if (!step) return;
    if (step.status === "scheduled" && campaign.startDate < isoDay()) {
      toast.error("The start date has passed, so this can't be scheduled. Create a new campaign with later dates.");
      return;
    }
    try {
      await setCampaignStatus(campaign.id, step.status);
      toast.success(step.done);
      onChanged();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "The campaign wasn't updated. Try again.");
    }
  }

  async function confirmDelete() {
    if (!deleting) return;
    try {
      await deleteCampaign(deleting.id);
      toast.success("Campaign deleted.");
      setDeleting(null);
      onDeleted();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "The campaign wasn't deleted. Try again.");
    }
  }

  const dialog = (
    <Dialog open={deleting !== null} onOpenChange={(open) => !open && setDeleting(null)} title="Delete this campaign?" description={deleting ? `“${deleting.name}” and its results will be removed. This can't be undone.` : undefined}>
      <DialogFooter className="border-t-0">
        <Button variant="ghost" onClick={() => setDeleting(null)}>Keep campaign</Button>
        <Button variant="danger" onClick={confirmDelete}>Delete campaign</Button>
      </DialogFooter>
    </Dialog>
  );

  return { advance, requestDelete: setDeleting, dialog };
}
