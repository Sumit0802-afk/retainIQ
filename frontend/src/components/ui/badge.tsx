import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

const tones = {
  neutral: "bg-raised text-muted-foreground",
  primary: "bg-primary-soft text-primary-text",
  accent: "bg-accent/15 text-accent",
  mauve: "bg-mauve/20 text-foreground",
  good: "bg-good/13 text-good",
  warning: "bg-warning/13 text-warning",
  serious: "bg-serious/13 text-serious",
  critical: "bg-critical/13 text-critical",
} as const;

export type Tone = keyof typeof tones;

export function Badge({ tone = "neutral", className, children }: { tone?: Tone; className?: string; children: ReactNode }) {
  return (
    <span className={cn("inline-flex items-center gap-1 whitespace-nowrap rounded-md px-2 py-0.5 text-[0.8125rem] font-medium [&_svg]:size-3.5", tones[tone], className)}>
      {children}
    </span>
  );
}
