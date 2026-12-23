"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ChevronLeft, Megaphone, Trash2 } from "lucide-react";
import { StatStrip } from "@/components/analytics/stat";
import { CampaignStatusBadge, describeOffer, formatLift, liftOf, SEGMENT_NAMES } from "@/components/campaigns/campaign-meta";
import { NEXT_STEP, useCampaignActions } from "@/components/campaigns/use-campaign-actions";
import { ChartCard } from "@/components/charts/chart-card";
import { Legend, LineTrend, MeterList, type Series } from "@/components/charts/charts";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Async, EmptyState } from "@/components/ui/states";
import { useResource } from "@/hooks/use-resource";
import { formatCurrency, formatDate, formatNumber, formatPercent } from "@/lib/format";
import { getCampaign } from "@/services/campaigns";
import type { Campaign, CampaignResults } from "@/types";

const PROGRESS: Series[] = [
  { key: "contacted", label: "Contacted", color: "var(--chart-1)" },
  { key: "accepted", label: "Accepted", color: "var(--chart-2)" },
];

function Results({ campaign, results }: { campaign: Campaign; results: CampaignResults }) {
  const lift = liftOf(campaign);
  return (
    <>
      <StatStrip items={[
        { label: "Contacted", value: formatNumber(results.contacted), note: `of ${formatNumber(campaign.audience)} in the audience` },
        { label: "Retained", value: formatNumber(results.retained), note: "Beyond the expected rate" },
        { label: "Revenue kept", value: formatCurrency(results.revenueRetained), note: "Next 12 months" },
        { label: "Spend", value: formatCurrency(results.spend), note: `${formatCurrency(results.spend / results.contacted)} per customer` },
      ]} />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Retention against holdout" description={lift === null ? "This campaign has no holdout group" : "Customers still subscribed"} />
          <div className="p-5">
            <p className="text-[2.25rem] font-semibold leading-none">{lift === null ? "Not measured" : formatLift(lift)}</p>
            <p className="mb-5 mt-1.5 text-muted-foreground">{lift === null ? "The expected rate is an estimate, so treat these results with care." : "Higher retention for customers who were contacted"}</p>
            <MeterList max={1} rows={[
              { label: "Contacted", value: results.treatedRetention, display: formatPercent(results.treatedRetention, 0) },
              { label: lift === null ? "Expected without the campaign" : "Holdout", value: results.holdoutRetention, display: formatPercent(results.holdoutRetention, 0), color: "var(--subtle)" },
            ]} />
          </div>
        </Card>
        <Card>
          <CardHeader title="Response" description="Share of contacted customers" />
          <div className="p-5"><MeterList max={results.contacted} rows={[
            { label: "Contacted", value: results.contacted, display: formatNumber(results.contacted) },
            { label: "Opened", value: results.opened, display: formatNumber(results.opened), detail: formatPercent(results.opened / results.contacted, 0) },
            { label: "Accepted", value: results.accepted, display: formatNumber(results.accepted), detail: formatPercent(results.accepted / results.contacted, 0) },
          ]} /></div>
        </Card>
      </div>
      <ChartCard title="Progress by week" description="Running totals" action={<Legend series={PROGRESS} className="hidden sm:flex" />} table={{ columns: ["Week", "Contacted", "Accepted"], rows: results.weekly.map((w) => [w.label, w.contacted, w.accepted]) }}>
        <LineTrend label="Customers contacted and accepted by week" data={results.weekly} series={PROGRESS} format="number" fromZero height={220} />
        <Legend series={PROGRESS} className="mt-3 sm:hidden" />
      </ChartCard>
    </>
  );
}

function CampaignDetail({ campaign, refresh }: { campaign: Campaign; refresh: () => void }) {
  const router = useRouter();
  const { advance, requestDelete, dialog } = useCampaignActions({ onChanged: refresh, onDeleted: () => router.push("/campaigns") });
  const step = NEXT_STEP[campaign.status];
  const setup: [string, string][] = [
    ["Audience", `${SEGMENT_NAMES[campaign.segment]}, ${formatNumber(campaign.audience)} customers`], ["Channel", campaign.channel], ["Offer", describeOffer(campaign)],
    ["Holdout", campaign.holdoutPercent ? `${campaign.holdoutPercent}%` : "None"], ["Dates", `${formatDate(campaign.startDate)} to ${formatDate(campaign.endDate)}`], ["Owner", campaign.owner],
  ];
  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1"><h1 className="min-w-0 text-[1.75rem] [overflow-wrap:anywhere] font-semibold leading-tight">{campaign.name}</h1><CampaignStatusBadge status={campaign.status} /></div>
        <div className="flex gap-2">
          <Button variant="danger" size="icon" aria-label="Delete campaign" onClick={() => requestDelete(campaign)}><Trash2 /></Button>
          {step && <Button variant={campaign.status === "draft" || campaign.status === "paused" ? "primary" : "outline"} onClick={() => advance(campaign)}>{step.label}</Button>}
        </div>
      </div>
      {campaign.results ? <Results campaign={campaign} results={campaign.results} /> : (
        <Card><EmptyState icon={Megaphone} title="No results yet" description={campaign.status === "draft" ? "Schedule this campaign to start collecting results." : `Results appear after the campaign starts on ${formatDate(campaign.startDate)}.`} /></Card>
      )}
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Setup" />
          <dl className="px-5 pb-3 pt-2">{setup.map(([label, value]) => <div key={label} className="flex justify-between gap-4 border-b py-2.5 last:border-0"><dt className="text-muted-foreground">{label}</dt><dd className="text-right font-medium">{value}</dd></div>)}</dl>
        </Card>
        <Card><CardHeader title="Message" /><p className="whitespace-pre-wrap break-words p-5 pt-3 text-muted-foreground">{campaign.message}</p></Card>
      </div>
      {dialog}
    </div>
  );
}

export function CampaignDetailView({ id }: { id: string }) {
  const resource = useResource(getCampaign, id);
  return (
    <>
      <Link href="/campaigns" className="mb-4 inline-flex items-center gap-1 rounded-sm text-muted-foreground hover:text-foreground"><ChevronLeft className="size-4" aria-hidden />Campaigns</Link>
      <Async resource={resource}>
        {(campaign) => campaign ? <CampaignDetail campaign={campaign} refresh={resource.refresh} /> : (
          <Card><EmptyState icon={Megaphone} title="Campaign not found" description="It may have been deleted, or the link may be wrong." action={<Button asChild variant="outline"><Link href="/campaigns">View all campaigns</Link></Button>} /></Card>
        )}
      </Async>
    </>
  );
}
