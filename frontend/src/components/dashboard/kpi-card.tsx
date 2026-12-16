import { Gem, IndianRupee, TrendingDown, Users, type LucideIcon } from "lucide-react";
import { Change } from "@/components/analytics/stat";
import { Sparkline } from "@/components/charts/charts";
import { Card } from "@/components/ui/card";
import { formatMetric } from "@/lib/format";
import { RANGE_LABELS } from "@/lib/labels";
import type { DateRange, Kpi } from "@/types";

const STYLES: Record<string, { icon: LucideIcon; color: string }> = {
  customers: { icon: Users, color: "var(--chart-1)" },
  churn: { icon: TrendingDown, color: "var(--critical)" },
  revenue: { icon: IndianRupee, color: "var(--chart-2)" },
  ltv: { icon: Gem, color: "var(--mauve)" },
};

export function KpiCard({ kpi, range }: { kpi: Kpi; range: DateRange }) {
  const { icon: Icon, color } = STYLES[kpi.id] ?? STYLES.customers;
  return (
    <Card className="flex flex-col justify-between overflow-hidden">
      <div className="px-4 pt-3.5">
        <h2 className="flex items-center gap-2 text-muted-foreground"><Icon className="hidden size-4 shrink-0 @md:block" style={{ color }} aria-hidden />{kpi.label}</h2>
        <p className="mt-1 text-[1.75rem] font-semibold leading-tight">{formatMetric(kpi.value, kpi.format)}</p>
        <Change value={kpi.change} unit={kpi.changeUnit} higherIsBetter={kpi.higherIsBetter} label={`vs ${RANGE_LABELS[range].replace("Last ", "")} ago`} />
      </div>
      <Sparkline values={kpi.trend} color={color} className="mt-2.5" />
    </Card>
  );
}
