import type { Tone } from "@/components/ui/badge";
import type { HealthBand } from "@/types/dashboard";

/** A health band keeps its name and colour everywhere on the dashboard. */
export const HEALTH: Record<HealthBand, { label: string; range: string; tone: Tone; color: string }> = {
  healthy: { label: "Healthy", range: "70 to 100", tone: "good", color: "var(--good)" },
  attention: { label: "Needs attention", range: "40 to 69", tone: "warning", color: "var(--warning)" },
  unhealthy: { label: "Unhealthy", range: "Under 40", tone: "critical", color: "var(--critical)" },
};
