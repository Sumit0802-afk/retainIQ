"use client";

import { Suspense, useEffect, useState, type ReactNode } from "react";
import { Toaster } from "sonner";
import { AssistantProvider } from "@/components/assistant/assistant-provider";
import { Header } from "@/components/header/header";
import { MobileNav, Sidebar } from "@/components/sidebar/sidebar";
import { useStore } from "@/lib/persistent-store";
import { themeStore } from "@/lib/stores";

export function AppShell({ children }: { children: ReactNode }) {
  const [navOpen, setNavOpen] = useState(false);
  const theme = useStore(themeStore);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  return (
    <AssistantProvider>
      <a href="#content" className="sr-only z-60 rounded-lg bg-primary-solid px-4 py-2 text-white focus:not-sr-only focus:fixed focus:left-3 focus:top-3">Skip to content</a>
      <div className="flex min-h-dvh">
        <Sidebar />
        <MobileNav open={navOpen} onOpenChange={setNavOpen} />
        <div className="flex min-w-0 flex-1 flex-col">
          <Header onOpenNav={() => setNavOpen(true)} />
          <main id="content" data-print="page" className="mx-auto w-full max-w-[1680px] flex-1 px-4 pb-10 pt-5 sm:px-6">
            <Suspense>{children}</Suspense>
          </main>
        </div>
      </div>
      <Toaster position="top-center" offset={76} mobileOffset={76} theme={theme === "light" ? "light" : "dark"} toastOptions={{ style: { background: "var(--card)", borderColor: "var(--border-strong)", color: "var(--foreground)", fontFamily: "var(--font-sans)", fontSize: "0.9375rem" } }} />
    </AssistantProvider>
  );
}
