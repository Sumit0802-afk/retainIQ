import type { ReactNode } from "react";
import { ArrowDown, ArrowUp, Minus } from "lucide-react";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface ChangeProps {
  /** Ratio for "%", or a difference in ratios for "pts". */
  value: number;
  unit?: "%" | "pts";
  higherIsBetter?: boolean;
  label?: string;
}

export function Change({ value, unit = "%", higherIsBetter = true, label = "vs previous period" }: ChangeProps) {
  const shown = Math.abs(value * 100).toFixed(1);
  const flat = shown === "0.0";
  const Icon = flat ? Minus : value > 0 ? ArrowUp : ArrowDown;
  return (
    <p className="text-sm text-subtle">
      <span className={cn("tabular inline-flex items-center gap-0.5 font-medium", flat ? "text-muted-foreground" : value > 0 === higherIsBetter ? "text-good" : "text-critical")}>
        <Icon className="size-3.5" aria-hidden />
        <span className="sr-only">{flat ? "No change" : value > 0 ? "Up" : "Down"}</span>
        {shown}{unit === "%" ? "%" : " pts"}
      </span>{" "}
      {label}
    </p>
  );
}

/** Headline figures that share one surface, split by rules. */
export function StatStrip({ items }: { items: { label: string; value: ReactNode; note?: ReactNode }[] }) {
  return (
    <Card className="overflow-hidden">
      <dl className="-ml-px -mt-px grid grid-cols-2 lg:grid-cols-4">
        {items.map((item) => (
          <div key={item.label} className="min-w-0 border-l border-t px-4 py-4 sm:px-5">
            <dt className="text-muted-foreground">{item.label}</dt>
            <dd className="mt-0.5">
              <span className="text-[1.625rem] font-semibold leading-tight">{item.value}</span>
              {item.note && <div className="mt-0.5 text-sm text-subtle">{item.note}</div>}
            </dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}
