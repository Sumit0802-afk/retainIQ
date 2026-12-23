"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { Menu as MenuIcon, MessageCircle, Moon, Search, Sun } from "lucide-react";
import { useAssistant } from "@/components/assistant/assistant-provider";
import { CommandSearch } from "@/components/header/command-search";
import { Notifications } from "@/components/header/notifications";
import { Button } from "@/components/ui/button";
import { Popover } from "@/components/ui/popover";
import { useStore } from "@/lib/persistent-store";
import { useAccount } from "@/lib/session";
import { dashboardAssistantStore, themeStore } from "@/lib/stores";
import { isMock } from "@/services/client";

function SampleDataNote() {
  return (
    <Popover
      trigger={
        <button type="button" className="h-8 whitespace-nowrap rounded-lg border border-dashed border-border-strong px-2.5 text-sm text-muted-foreground transition-colors hover:bg-raised hover:text-foreground">
          Sample<span className="hidden sm:inline"> data</span>
        </button>
      }
      className="p-4"
    >
      <p className="font-semibold">You are viewing sample data</p>
      <p className="mt-1 text-muted-foreground">
        Every customer, score and campaign is invented. Leaving risk and LTV figures come from a simple formula, not a trained model. Changes you make stay in this browser.
      </p>
    </Popover>
  );
}

export function Header({ onOpenNav }: { onOpenNav: () => void }) {
  const [searchOpen, setSearchOpen] = useState(false);
  const { setOpen } = useAssistant();
  const { hasData } = useAccount();
  const pathname = usePathname();
  const theme = useStore(themeStore);
  const light = theme === "light";
  const assistantDocked = useStore(dashboardAssistantStore).open;
  const onDashboard = pathname === "/dashboard" && hasData;

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setSearchOpen((open) => !open);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  function openAssistant() {
    // Wide screens have room for it beside the dashboard.
    if (onDashboard && !isMock && window.matchMedia("(min-width: 96rem)").matches) dashboardAssistantStore.set({ open: true });
    else setOpen(true);
  }

  return (
    <header data-print="hide" className="sticky top-0 z-30 flex h-16 shrink-0 items-center gap-2 border-b bg-background px-4 sm:gap-3 sm:px-6">
      <Button variant="ghost" size="icon" aria-label="Open navigation" className="-ml-2 lg:hidden" onClick={onOpenNav}><MenuIcon /></Button>
      <button type="button" onClick={() => setSearchOpen(true)} className="flex h-10 min-w-0 max-w-xl flex-1 items-center gap-2.5 rounded-lg border bg-card px-3 text-left text-subtle transition-colors hover:border-border-strong">
        <Search className="size-4 shrink-0" aria-hidden />
        <span className="truncate">Search<span className="hidden sm:inline"> customers and pages</span></span>
        <kbd className="ml-auto hidden rounded border px-1.5 font-sans text-xs sm:block">Ctrl K</kbd>
      </button>
      <div className="ml-auto flex items-center gap-1 sm:gap-1.5">
        {isMock && <SampleDataNote />}
        {pathname !== "/assistant" && (
          <Button variant="ghost" size="icon" aria-label="Open AI Assistant" className={onDashboard ? (isMock ? "xl:hidden" : assistantDocked ? "2xl:hidden" : undefined) : undefined} onClick={openAssistant}><MessageCircle /></Button>
        )}
        <Notifications />
        <Button variant="ghost" size="icon" aria-label={light ? "Use dark theme" : "Use light theme"} className="hidden sm:inline-flex" onClick={() => themeStore.set(light ? "slate" : "light")}>
          {light ? <Moon /> : <Sun />}
        </Button>
      </div>
      <CommandSearch open={searchOpen} onOpenChange={setSearchOpen} />
    </header>
  );
}
