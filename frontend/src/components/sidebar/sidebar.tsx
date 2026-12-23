"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { toast } from "sonner";
import { Building2, ChevronsUpDown, LogOut, PanelLeftClose, PanelLeftOpen, Palette, UserRound } from "lucide-react";
import { LogoMark } from "@/components/sidebar/logo";
import { NAV_GROUPS } from "@/components/sidebar/navigation";
import { Avatar } from "@/components/customers/avatar";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Menu, MenuItem, MenuSeparator } from "@/components/ui/menu";
import { useStore } from "@/lib/persistent-store";
import { useAccount } from "@/lib/session";
import { sidebarStore } from "@/lib/stores";
import { cn } from "@/lib/utils";
import { logout } from "@/services/account";
import { isMock } from "@/services/client";

function Brand({ collapsed, onNavigate }: { collapsed?: boolean; onNavigate?: () => void }) {
  return (
    <Link href="/dashboard" onClick={onNavigate} aria-label="RetainIQ dashboard" className="flex min-w-0 items-center gap-2.5 rounded-md">
      <LogoMark className="size-8 shrink-0" />
      {!collapsed && <span className="text-[1.3rem] font-bold tracking-[-0.01em]">RetainIQ</span>}
    </Link>
  );
}

function NavLinks({ collapsed, onNavigate }: { collapsed?: boolean; onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Main" className="scroll-slim min-h-0 flex-1 overflow-y-auto overflow-x-hidden px-3 py-2">
      {NAV_GROUPS.map((group, index) => (
        <ul key={group[0].href} className={cn("grid gap-0.5", index > 0 && "mt-3 border-t pt-3")}>
          {group.map(({ href, label, icon: Icon }) => {
            const active = pathname === href || pathname.startsWith(`${href}/`);
            return (
              <li key={href}>
                <Link
                  href={href}
                  onClick={onNavigate}
                  aria-current={active ? "page" : undefined}
                  aria-label={collapsed ? label : undefined}
                  title={collapsed ? label : undefined}
                  className={cn(
                    "flex h-10 items-center gap-3 rounded-lg px-3 text-muted-foreground transition-colors hover:bg-raised/60 hover:text-foreground focus-visible:outline-offset-[-2px]",
                    active && "bg-primary-soft font-medium text-foreground hover:bg-primary-soft",
                    collapsed && "justify-center px-0",
                  )}
                >
                  <Icon className={cn("size-[1.125rem] shrink-0", active && "text-primary-text")} aria-hidden />
                  {!collapsed && <span className="truncate">{label}</span>}
                </Link>
              </li>
            );
          })}
        </ul>
      ))}
    </nav>
  );
}

function ProfileMenu({ collapsed, onNavigate }: { collapsed?: boolean; onNavigate?: () => void }) {
  const { user, organization } = useAccount();
  const signOut = () => void logout().catch(() => toast.error("You are still signed in. Check that the API is running, then try again."));
  return (
    <div className="border-t p-3">
      <Menu
        side="top"
        align="start"
        trigger={
          <button type="button" aria-label={`Account menu for ${user.name}`} className={cn("flex w-full items-center gap-2.5 rounded-lg p-1.5 text-left transition-colors hover:bg-raised/60 focus-visible:outline-offset-[-2px]", collapsed && "justify-center")}>
            <Avatar name={user.name} />
            {!collapsed && (
              <>
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-medium leading-tight">{user.name}</span>
                  <span className="block truncate text-sm text-subtle">{organization.name}</span>
                </span>
                <ChevronsUpDown className="size-4 text-subtle" aria-hidden />
              </>
            )}
          </button>
        }
      >
        <MenuItem asChild><Link href="/settings?tab=profile" onClick={onNavigate}><UserRound />Profile</Link></MenuItem>
        <MenuItem asChild><Link href="/settings?tab=organization" onClick={onNavigate}><Building2 />Organization</Link></MenuItem>
        <MenuItem asChild><Link href="/settings?tab=appearance" onClick={onNavigate}><Palette />Appearance</Link></MenuItem>
        {!isMock && (
          <>
            <MenuSeparator />
            <MenuItem onSelect={signOut}><LogOut />Sign out</MenuItem>
          </>
        )}
      </Menu>
    </div>
  );
}

export function Sidebar() {
  const { collapsed } = useStore(sidebarStore);
  const Icon = collapsed ? PanelLeftOpen : PanelLeftClose;
  return (
    <aside data-print="hide" className={cn("sticky top-0 hidden h-dvh shrink-0 flex-col border-r bg-sidebar transition-[width] duration-200 lg:flex", collapsed ? "w-[4.25rem]" : "w-60")}>
      <div className={cn("flex items-center justify-between gap-2 px-4", collapsed ? "flex-col pb-1 pt-4" : "h-16")}>
        <Brand collapsed={collapsed} />
        <Button variant="ghost" size="icon-sm" aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-expanded={!collapsed} onClick={() => sidebarStore.set({ collapsed: !collapsed })}>
          <Icon />
        </Button>
      </div>
      <NavLinks collapsed={collapsed} />
      <ProfileMenu collapsed={collapsed} />
    </aside>
  );
}

export function MobileNav({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const close = () => onOpenChange(false);
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="Navigation" kind="sheet-left" hideHeader className="bg-sidebar lg:hidden">
      <div className="flex h-16 items-center px-5"><Brand onNavigate={close} /></div>
      <NavLinks onNavigate={close} />
      <ProfileMenu onNavigate={close} />
    </Dialog>
  );
}
