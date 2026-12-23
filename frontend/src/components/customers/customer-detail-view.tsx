"use client";

import { useState } from "react";
import Link from "next/link";
import { ChevronLeft, Copy, MessageCircle, UserX } from "lucide-react";
import { toast } from "sonner";
import { StatStrip } from "@/components/analytics/stat";
import { useAssistant } from "@/components/assistant/assistant-provider";
import { ChartCard } from "@/components/charts/chart-card";
import { Bars } from "@/components/charts/charts";
import { RISK_COLORS } from "@/components/charts/colors";
import { Avatar } from "@/components/customers/avatar";
import { PlanBadge, RISK_TONES, StatusBadge } from "@/components/customers/badges";
import { OfferDialog } from "@/components/customers/offer-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Async, EmptyState } from "@/components/ui/states";
import { useResource } from "@/hooks/use-resource";
import { formatCurrency, formatDate, formatPercent } from "@/lib/format";
import { RISK_LABELS } from "@/lib/labels";
import { getCustomer } from "@/services/customers";
import type { Customer } from "@/types";

function RiskCard({ customer }: { customer: Customer }) {
  if (customer.cancelledDate) {
    return (
      <Card>
        <CardHeader title="Leaving risk" />
        <p className="p-5 pt-3 text-muted-foreground">This customer cancelled on {formatDate(customer.cancelledDate)}, so they no longer have a risk score.</p>
      </Card>
    );
  }
  const color = RISK_COLORS[customer.riskBand];
  return (
    <Card>
      <CardHeader title="Leaving risk" description="Likelihood of cancelling in the next 30 days" action={<Badge tone={RISK_TONES[customer.riskBand]}>{RISK_LABELS[customer.riskBand]}</Badge>} />
      <div className="p-5 pt-3">
        <p className="text-[2.5rem] font-semibold leading-none">{formatPercent(customer.churnProbability, 0)}</p>
        <div className="mt-4 flex h-3 gap-0.5 overflow-hidden rounded-md bg-raised" aria-hidden>
          {customer.riskDrivers.map((d, i) => <div key={d.label} style={{ width: `${d.points * 100}%`, background: color, opacity: 1 - i * 0.18 }} />)}
        </div>
        <p className="mb-2 mt-5 font-medium">What makes up the score</p>
        <ul className="divide-y">
          {customer.riskDrivers.map((d, i) => (
            <li key={d.label} className="flex items-center gap-3 py-2.5">
              <span className="size-2.5 shrink-0 rounded-xs" style={{ background: color, opacity: 1 - i * 0.18 }} aria-hidden />
              <span className="min-w-0 flex-1"><span className="block leading-snug">{d.label}</span><span className="block text-sm text-subtle">{d.detail}</span></span>
              <span className="tabular font-semibold">{(d.points * 100).toFixed(0)} pts</span>
            </li>
          ))}
        </ul>
      </div>
    </Card>
  );
}

function Details({ customer }: { customer: Customer }) {
  const facts: [string, string][] = [
    ["Customer ID", customer.id],
    ["City", customer.city],
    ["Plan", customer.plan],
    ["Billing", customer.mrr ? customer.billingCycle : "None"],
    ["Seats", String(customer.seats)],
    ["Customer since", formatDate(customer.signupDate)],
    ...(customer.cancelledDate ? [["Cancelled", formatDate(customer.cancelledDate)] as [string, string]] : []),
    ["Failed payments, 90 days", String(customer.paymentFailures90d)],
    ["Support tickets, 90 days", String(customer.supportTickets90d)],
  ];
  return (
    <Card>
      <CardHeader title="Subscription and account" />
      <dl className="px-5 pb-4 pt-2">
        {facts.map(([label, value]) => (
          <div key={label} className="flex justify-between gap-4 border-b py-2.5 last:border-0"><dt className="text-muted-foreground">{label}</dt><dd className="tabular text-right font-medium">{value}</dd></div>
        ))}
      </dl>
    </Card>
  );
}

function CustomerDetail({ customer }: { customer: Customer }) {
  const [offering, setOffering] = useState(false);
  const { send, setOpen } = useAssistant();
  const usage = customer.weeklyUsage.map((sessions, i) => ({ label: `W${i + 1}`, period: i === 11 ? "Latest week" : `${11 - i} ${i === 10 ? "week" : "weeks"} ago`, sessions }));

  async function copyEmail() {
    try {
      await navigator.clipboard.writeText(customer.email);
      toast.success("Email address copied.");
    } catch {
      toast.error(`Your browser blocked copying. The address is ${customer.email}`);
    }
  }

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center gap-4">
        <Avatar name={customer.name} large />
        <div className="min-w-0 flex-1 basis-60">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <h1 className="min-w-0 text-[1.75rem] [overflow-wrap:anywhere] font-semibold leading-tight">{customer.name}</h1>
            <span className="flex gap-1.5"><PlanBadge plan={customer.plan} /><StatusBadge status={customer.status} /></span>
          </div>
          <p className="flex flex-wrap items-center gap-x-2 text-muted-foreground">
            {customer.company}
            <button type="button" onClick={copyEmail} className="inline-flex min-w-0 items-center gap-1.5 break-all rounded-sm text-left hover:text-foreground">{customer.email}<Copy className="size-3.5 shrink-0" aria-label="Copy email address" /></button>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={() => { send(`Tell me about ${customer.name}`); setOpen(true); }}><MessageCircle />Ask assistant</Button>
          {!customer.cancelledDate && <Button onClick={() => setOffering(true)}>Make an offer</Button>}
        </div>
      </div>
      <StatStrip items={[
        { label: "Monthly revenue", value: formatCurrency(customer.cancelledDate ? 0 : customer.mrr), note: customer.cancelledDate ? `Was ${formatCurrency(customer.mrr)}` : customer.billingCycle === "Annual" ? "Billed yearly" : "Billed monthly" },
        { label: "Revenue to date", value: formatCurrency(customer.revenueToDate), note: `Since ${formatDate(customer.signupDate)}` },
        { label: "Next 12 months", value: formatCurrency(customer.predictedLtv), note: "Expected revenue" },
        { label: "Engagement", value: `${customer.engagement}/100`, note: `Last active ${customer.lastActiveDays === 0 ? "today" : `${customer.lastActiveDays} ${customer.lastActiveDays === 1 ? "day" : "days"} ago`}` },
      ]} />
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className="grid gap-4">
          <ChartCard title="Weekly sessions" description={customer.cancelledDate ? "Last 12 weeks before cancelling" : "Last 12 weeks"} table={{ columns: ["Week", "Sessions"], rows: usage.map((u) => [u.period, u.sessions]) }}>
            <Bars label={`Weekly sessions for ${customer.name}`} data={usage} series={[{ key: "sessions", label: "Sessions", color: "var(--chart-1)" }]} format="number" tooltipKey="period" height={220} />
          </ChartCard>
          <Details customer={customer} />
        </div>
        <RiskCard customer={customer} />
      </div>
      <OfferDialog customer={offering ? customer : null} onClose={() => setOffering(false)} />
    </div>
  );
}

export function CustomerDetailView({ id }: { id: string }) {
  const resource = useResource(getCustomer, id);
  return (
    <>
      <Link href="/customers" className="mb-4 inline-flex items-center gap-1 rounded-sm text-muted-foreground hover:text-foreground"><ChevronLeft className="size-4" aria-hidden />Customers</Link>
      <Async resource={resource}>
        {(customer) => customer ? <CustomerDetail customer={customer} /> : (
          <Card><EmptyState icon={UserX} title="Customer not found" description={`No customer has the ID ${id}. It may have been mistyped.`} action={<Button asChild variant="outline"><Link href="/customers">View all customers</Link></Button>} /></Card>
        )}
      </Async>
    </>
  );
}
