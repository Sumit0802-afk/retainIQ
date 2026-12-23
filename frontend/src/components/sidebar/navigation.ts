import {
  Blocks, ChartNoAxesCombined, FileUp, Gem, House, Megaphone, MessageCircle, ScrollText, Settings, SlidersHorizontal, TrendingDown, Users, type LucideIcon,
} from "lucide-react";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
}

/** Grouped by the job: understand customers, act on it, then check the results. */
export const NAV_GROUPS: NavItem[][] = [
  [
    { href: "/dashboard", label: "Dashboard", icon: House },
    { href: "/customers", label: "Customers", icon: Users },
    { href: "/churn", label: "Leaving Risk", icon: TrendingDown },
    { href: "/ltv", label: "LTV Analytics", icon: Gem },
    { href: "/segments", label: "Segmentation", icon: Blocks },
  ],
  [
    { href: "/campaigns", label: "Campaigns", icon: Megaphone },
    { href: "/simulator", label: "Revenue Simulator", icon: SlidersHorizontal },
    { href: "/assistant", label: "AI Assistant", icon: MessageCircle },
  ],
  [
    { href: "/import", label: "Import data", icon: FileUp },
    { href: "/reports", label: "Reports", icon: ScrollText },
    { href: "/models", label: "Model Monitor", icon: ChartNoAxesCombined },
    { href: "/settings", label: "Settings", icon: Settings },
  ],
];

export const NAV_ITEMS = NAV_GROUPS.flat();
