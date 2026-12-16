"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Ellipsis, Megaphone, Plus, Search } from "lucide-react";
import { StatStrip } from "@/components/analytics/stat";
import { CampaignFormDialog } from "@/components/campaigns/campaign-form";
import { CampaignStatusBadge, describeOffer, formatLift, liftOf, SEGMENT_NAMES } from "@/components/campaigns/campaign-meta";
import { NEXT_STEP, useCampaignActions } from "@/components/campaigns/use-campaign-actions";
import { MeterList } from "@/components/charts/charts";
import { PageHeader } from "@/components/layout/page-header";
import { DataTable, type Column } from "@/components/tables/data-table";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Input } from "@/components/ui/form";
import { Menu, MenuItem, MenuSeparator } from "@/components/ui/menu";
import { Async, EmptyState } from "@/components/ui/states";
import { TabList, Tabs } from "@/components/ui/tabs";
import { useResource } from "@/hooks/use-resource";
import { formatCurrency, formatDate, formatNumber } from "@/lib/format";
import { sum } from "@/lib/utils";
import { getCampaigns } from "@/services/campaigns";
import type { Campaign, SegmentId } from "@/types";

type Filter = "all" | "live" | "upcoming" | "completed";
const FILTERS: { value: Filter; label: string }[] = [
  { value: "all", label: "All campaigns" }, { value: "live", label: "Running" }, { value: "upcoming", label: "Drafts and scheduled" }, { value: "completed", label: "Completed" },
];
const matches = (c: Campaign, filter: Filter) =>
  filter === "all" || (filter === "live" ? ["active", "paused"] : filter === "upcoming" ? ["draft", "scheduled"] : ["completed"]).includes(c.status);

function Performance({ campaigns }: { campaigns: Campaign[] }) {
  const measured = campaigns.filter((c) => liftOf(c) !== null).sort((a, b) => liftOf(b)! - liftOf(a)!);
  if (!measured.length) return null;
  return (
    <Card>
      <CardHeader title="What worked" description="Retention gained over customers who were not contacted" />
      <div className="p-5"><MeterList rows={measured.map((c) => ({ label: c.name, value: Math.max(0, liftOf(c)!), display: formatLift(liftOf(c)!), detail: describeOffer(c) }))} /></div>
    </Card>
  );
}

function CampaignsContent({ campaigns, refresh, onCreate }: { campaigns: Campaign[]; refresh: () => void; onCreate: () => void }) {
  const [filter, setFilter] = useState<Filter>("all");
  const [term, setTerm] = useState("");
  const { advance, requestDelete, dialog } = useCampaignActions({ onChanged: refresh, onDeleted: refresh });
  const withResults = campaigns.filter((c) => c.results);
  const rows = campaigns.filter((c) => matches(c, filter) && c.name.toLowerCase().includes(term.trim().toLowerCase()));

  const columns: Column<Campaign>[] = [
    { key: "name", header: "Campaign", mobile: "title", sortValue: (c) => c.name, cell: (c) => (
      <Link href={`/campaigns/${c.id}`} className="group block min-w-0 rounded-md"><span className="block font-medium leading-snug underline-offset-4 group-hover:underline">{c.name}</span><span className="block text-sm text-subtle">{c.channel}, {describeOffer(c)}</span></Link>
    ) },
    { key: "status", header: "Status", sortValue: (c) => c.status, cell: (c) => <CampaignStatusBadge status={c.status} /> },
    { key: "audience", header: "Audience", sortValue: (c) => c.audience, cell: (c) => <>{SEGMENT_NAMES[c.segment]}<span className="block text-sm text-subtle">{formatNumber(c.audience)} customers</span></> },
    { key: "dates", header: "Dates", sortValue: (c) => c.startDate, className: "hidden @5xl:table-cell whitespace-nowrap", cell: (c) => <>{formatDate(c.startDate)}<span className="block text-sm text-subtle">to {formatDate(c.endDate)}</span></> },
    { key: "lift", header: "Lift", numeric: true, sortValue: (c) => liftOf(c) ?? -1, cell: (c) => { const lift = liftOf(c); return lift === null ? <span className="text-sm text-subtle">{c.results ? "No holdout" : "Not started"}</span> : formatLift(lift); } },
    { key: "revenue", header: "Revenue kept", numeric: true, sortValue: (c) => c.results?.revenueRetained ?? -1, cell: (c) => (c.results ? formatCurrency(c.results.revenueRetained) : <span className="text-sm text-subtle">None yet</span>) },
    { key: "action", header: "Actions", mobile: "action", cell: (c) => (
      <Menu trigger={<Button variant="ghost" size="icon-sm" aria-label={`Actions for ${c.name}`}><Ellipsis /></Button>}>
        <MenuItem asChild><Link href={`/campaigns/${c.id}`}>View details</Link></MenuItem>
        {NEXT_STEP[c.status] && <MenuItem onSelect={() => advance(c)}>{NEXT_STEP[c.status]!.label}</MenuItem>}
        <MenuSeparator />
        <MenuItem danger onSelect={() => requestDelete(c)}>Delete</MenuItem>
      </Menu>
    ) },
  ];

  return (
    <div className="grid gap-4">
      <StatStrip items={[
        { label: "Running now", value: campaigns.filter((c) => c.status === "active").length, note: `${campaigns.filter((c) => c.status === "scheduled").length} scheduled` },
        { label: "Customers contacted", value: formatNumber(sum(withResults, (c) => c.results!.contacted)), note: `${withResults.length} campaigns` },
        { label: "Customers retained", value: formatNumber(sum(withResults, (c) => c.results!.retained)), note: "Beyond the expected rate" },
        { label: "Revenue kept", value: formatCurrency(sum(withResults, (c) => c.results!.revenueRetained)), note: `${formatCurrency(sum(withResults, (c) => c.results!.spend))} spent` },
      ]} />
      <div className="grid items-start gap-4 2xl:grid-cols-[minmax(0,5fr)_minmax(0,2fr)]">
        <Card>
          <Tabs value={filter} onValueChange={(v) => setFilter(v as Filter)}><TabList items={FILTERS} label="Filter campaigns" className="px-5 pt-3" /></Tabs>
          <div className="relative m-4 sm:w-72">
            <Search className="pointer-events-none absolute left-3 top-2.5 size-4 text-subtle" aria-hidden />
            <Input type="search" aria-label="Search campaigns" placeholder="Campaign name" value={term} onChange={(e) => setTerm(e.target.value)} className="pl-9" />
          </div>
          <div className="border-t">
            <DataTable caption="Retention campaigns" columns={columns} rows={rows} rowKey={(c) => c.id} empty={<EmptyState icon={Megaphone} title="No campaigns here" description={term ? "No campaign name matches your search." : "Campaigns with this status will appear here."} action={<Button variant="outline" onClick={onCreate}>Create campaign</Button>} />} />
          </div>
        </Card>
        <Performance campaigns={campaigns} />
      </div>
      {dialog}
    </div>
  );
}

export function CampaignsView() {
  const params = useSearchParams();
  const router = useRouter();
  const resource = useResource(getCampaigns, undefined);
  const requested = params.get("new");
  const segment: SegmentId = requested && requested in SEGMENT_NAMES ? (requested as SegmentId) : "at-risk";
  const open = () => window.history.replaceState(null, "", "/campaigns?new=at-risk");
  const close = () => window.history.replaceState(null, "", "/campaigns");

  return (
    <>
      <PageHeader title="Campaigns" description="Plan retention campaigns and measure them against customers you left alone." actions={<Button onClick={open}><Plus />Create campaign</Button>} />
      <Async resource={resource}>{(campaigns) => <CampaignsContent campaigns={campaigns} refresh={resource.refresh} onCreate={open} />}</Async>
      <CampaignFormDialog open={requested !== null} segment={segment} onClose={close} onCreated={(campaign) => router.push(`/campaigns/${campaign.id}`)} />
    </>
  );
}
