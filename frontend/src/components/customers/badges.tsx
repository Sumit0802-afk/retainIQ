import { Badge, type Tone } from "@/components/ui/badge";
import { formatPercent } from "@/lib/format";
import { RISK_LABELS, STATUS_LABELS } from "@/lib/labels";
import type { Customer, CustomerStatus, Plan, RiskBand } from "@/types";

export const RISK_TONES: Record<RiskBand, Tone> = { low: "good", medium: "warning", high: "serious", critical: "critical" };
const STATUS_TONES: Record<CustomerStatus, Tone> = { active: "good", past_due: "warning", cancelled: "neutral" };
const PLAN_TONES: Record<Plan, Tone> = { Premium: "primary", Business: "accent", Free: "mauve" };

export function RiskBadge({ customer, short }: { customer: Customer; /** Hides the level name, which stays available to screen readers. */ short?: boolean }) {
  if (customer.cancelledDate) return <span className="text-subtle">Not scored</span>;
  return (
    <Badge tone={RISK_TONES[customer.riskBand]} className="tabular">
      {formatPercent(customer.churnProbability, 0)} <span className={short ? "sr-only" : undefined}>{RISK_LABELS[customer.riskBand].toLowerCase()}</span>
    </Badge>
  );
}

export const StatusBadge = ({ status }: { status: CustomerStatus }) => <Badge tone={STATUS_TONES[status]}>{STATUS_LABELS[status]}</Badge>;
export const PlanBadge = ({ plan }: { plan: Plan }) => <Badge tone={PLAN_TONES[plan]}>{plan}</Badge>;
