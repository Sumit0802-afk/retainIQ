"use client";

import { Suspense, useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Database, LoaderCircle } from "lucide-react";
import { Toaster } from "sonner";
import { AssistantProvider } from "@/components/assistant/assistant-provider";
import { Header } from "@/components/header/header";
import { MobileNav, Sidebar } from "@/components/sidebar/sidebar";
import { Welcome } from "@/components/welcome/welcome";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/states";
import { useStore } from "@/lib/persistent-store";
import { AUTH_PATHS, safeNextPath, useSession } from "@/lib/session";
import { themeStore } from "@/lib/stores";
import { useIsWelcoming } from "@/lib/welcome";
import { loadSession } from "@/services/account";
import type { Account } from "@/types";

const LOGIN_PATH = "/login";
/** These work before a company has any customers. */
const EMPTY_COMPANY_PATHS = ["/settings", "/import"];
/** Anyone can read these, signed in or not. */
const OPEN_PATHS = ["/terms", "/privacy"];

function SignedInShell({ account, children }: { account: Account; children: ReactNode }) {
  const [navOpen, setNavOpen] = useState(false);
  const pathname = usePathname();
  return (
    <AssistantProvider>
      <a href="#content" className="sr-only z-60 rounded-lg bg-primary-solid px-4 py-2 text-white focus:not-sr-only focus:fixed focus:left-3 focus:top-3">Skip to content</a>
      <div className="flex min-h-dvh">
        <Sidebar />
        <MobileNav open={navOpen} onOpenChange={setNavOpen} />
        <div className="flex min-w-0 flex-1 flex-col">
          <Header onOpenNav={() => setNavOpen(true)} />
          <main id="content" data-print="page" className="mx-auto w-full max-w-[1680px] flex-1 px-4 pb-10 pt-5 sm:px-6">
            {account.hasData || EMPTY_COMPANY_PATHS.includes(pathname) ? <Suspense>{children}</Suspense> : (
              <Card>
                <EmptyState icon={Database} title={`${account.organization.name} has no customers yet`} description="Your dashboards and scores appear here once you add your company's customer data." action={<Button asChild><Link href="/import">Import data</Link></Button>} />
              </Card>
            )}
          </main>
        </div>
      </div>
    </AssistantProvider>
  );
}

/** Blank at first, because the answer usually comes at once. A sleeping server needs about a minute. */
function Waiting() {
  const [isSlow, setIsSlow] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setIsSlow(true), 3000);
    return () => clearTimeout(timer);
  }, []);
  return (
    <main role="status" className="mx-auto max-w-lg px-4 py-20">
      {isSlow ? <Card><EmptyState icon={LoaderCircle} title="RetainIQ is waking up" description="The server sleeps when nobody uses it. This takes about a minute, and the page opens by itself." /></Card> : <p className="sr-only">Loading</p>}
    </main>
  );
}

/** Decides between the login page and the app. The API checks every request itself, so this is not what protects the data. */
export function AppShell({ children }: { children: ReactNode }) {
  const theme = useStore(themeStore);
  const session = useSession();
  const isWelcoming = useIsWelcoming();
  const pathname = usePathname();
  const router = useRouter();
  const onLogin = AUTH_PATHS.includes(pathname);
  const isOpen = OPEN_PATHS.includes(pathname);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    void loadSession();
    // Someone may have signed out, or in as another user, in a different tab.
    const recheck = () => document.visibilityState === "visible" && void loadSession();
    document.addEventListener("visibilitychange", recheck);
    return () => document.removeEventListener("visibilitychange", recheck);
  }, []);

  useEffect(() => {
    if (session.status === "signed-out" && !onLogin && !isOpen) {
      const wanted = window.location.pathname + window.location.search;
      router.replace(wanted === "/dashboard" ? LOGIN_PATH : `${LOGIN_PATH}?next=${encodeURIComponent(wanted)}`);
    }
    if (session.status === "signed-in" && onLogin) router.replace(safeNextPath(new URLSearchParams(window.location.search).get("next")));
  }, [session.status, onLogin, isOpen, router]);

  let content: ReactNode;
  if (isOpen) content = children;
  else if (session.status === "unreachable") {
    content = (
      <main className="mx-auto max-w-lg px-4 py-20">
        <Card role="alert"><EmptyState title="RetainIQ can't be reached" description={process.env.NODE_ENV === "production" ? "Check your internet connection, then try again in a minute." : "Check that the API and the database are running, then try again."} action={<Button variant="outline" onClick={() => void loadSession()}>Try again</Button>} /></Card>
      </main>
    );
  } else if (onLogin && session.status === "signed-out") content = children;
  else if (!onLogin && session.status === "signed-in") {
    // The key starts every page afresh when the user changes.
    content = <SignedInShell key={session.account.user.id} account={session.account}>{children}</SignedInShell>;
  } else content = <Waiting />;

  return (
    <>
      {content}
      {isWelcoming && session.status === "signed-in" && <Welcome account={session.account} />}
      <Toaster position="top-center" offset={76} mobileOffset={76} theme={theme === "light" ? "light" : "dark"} toastOptions={{ style: { background: "var(--card)", borderColor: "var(--border-strong)", color: "var(--foreground)", fontFamily: "var(--font-sans)", fontSize: "0.9375rem" } }} />
    </>
  );
}
