import { Badge, type Tone } from "@/components/ui/badge";
import { CAMPAIGN_STATUS_LABELS } from "@/lib/labels";
import type { Campaign, CampaignStatus, SegmentId } from "@/types";

const TONES: Record<CampaignStatus, Tone> = { draft: "neutral", scheduled: "accent", active: "good", paused: "warning", completed: "primary" };

export const CampaignStatusBadge = ({ status }: { status: CampaignStatus }) => <Badge tone={TONES[status]}>{CAMPAIGN_STATUS_LABELS[status]}</Badge>;

export const SEGMENT_NAMES: Record<SegmentId, string> = {
  premium: "Premium", business: "Business", free: "Free", "high-value": "High value", "at-risk": "At risk",
  "power-users": "Power users", steady: "Steady", drifting: "Drifting", dormant: "Dormant",
};

export const describeOffer = (c: Campaign) => (c.offer === "Discount" ? `${c.discountPercent}% discount` : c.offer);

/** Retention gained over the holdout group, or null when there is nothing to compare with. */
export const liftOf = (c: Campaign) => (c.results && c.holdoutPercent > 0 ? c.results.treatedRetention - c.results.holdoutRetention : null);
export const formatLift = (lift: number) => `${lift >= 0 ? "+" : ""}${(lift * 100).toFixed(0)} pts`;
