import type { Campaign, CampaignInput, CampaignStatus } from "@/types";
import { createPersistentStore } from "@/lib/persistent-store";
import { createId } from "@/lib/utils";
import { campaigns as sampleCampaigns } from "@/mocks/campaigns";
import { segmentMembers } from "@/mocks/metrics";
import { request } from "./client";

/** Sample mode keeps campaign changes in this browser. Nothing is ever sent to customers. */
const store = createPersistentStore<Campaign[]>("campaigns", sampleCampaigns);

export const getCampaigns = () => request<Campaign[]>({ path: "/campaigns", mock: store.get });

export const getCampaign = (id: string) =>
  request<Campaign | null>({ path: `/campaigns/${encodeURIComponent(id)}`, mock: () => store.get().find((c) => c.id === id) ?? null, nullIfMissing: true });

export const createCampaign = (input: CampaignInput, owner: string) =>
  request<Campaign>({
    path: "/campaigns",
    method: "POST",
    body: input,
    mock: () => {
      const campaign: Campaign = { ...input, id: createId("cmp"), owner, audience: segmentMembers(input.segment).length, results: null };
      store.set((list) => [campaign, ...list]);
      return campaign;
    },
  });

export const setCampaignStatus = (id: string, status: CampaignStatus) =>
  request<void>({
    path: `/campaigns/${encodeURIComponent(id)}`,
    method: "PATCH",
    body: { status },
    mock: () => store.set((list) => list.map((c) => (c.id === id ? { ...c, status } : c))),
  });

export const deleteCampaign = (id: string) =>
  request<void>({
    path: `/campaigns/${encodeURIComponent(id)}`,
    method: "DELETE",
    mock: () => store.set((list) => list.filter((c) => c.id !== id)),
  });

export interface OfferInput {
  customerId: string;
  offer: string;
  message: string;
}

export const sendOffer = (input: OfferInput) =>
  request<void>({ path: "/offers", method: "POST", body: input, mock: () => undefined, delay: 400 });
