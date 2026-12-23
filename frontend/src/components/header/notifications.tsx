"use client";

import { useState } from "react";
import Link from "next/link";
import { Bell } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Popover } from "@/components/ui/popover";
import { useResource } from "@/hooks/use-resource";
import { useStore } from "@/lib/persistent-store";
import { readNotificationsStore } from "@/lib/stores";
import { cn } from "@/lib/utils";
import { getNotifications } from "@/services/notifications";

export function Notifications() {
  const [open, setOpen] = useState(false);
  const { data = [] } = useResource(getNotifications, undefined);
  const read = useStore(readNotificationsStore);
  const unread = data.filter((n) => !read.includes(n.id));
  const markRead = (ids: string[]) => readNotificationsStore.set((current) => [...new Set([...current, ...ids])]);

  return (
    <Popover
      open={open}
      onOpenChange={setOpen}
      trigger={
        <Button variant="ghost" size="icon" aria-label={unread.length ? `Notifications, ${unread.length} unread` : "Notifications"} className="relative">
          <Bell />
          {unread.length > 0 && <span className="absolute right-1 top-1 flex size-4 items-center justify-center rounded-full bg-critical text-[0.6875rem] font-bold leading-none text-background">{unread.length}</span>}
        </Button>
      }
    >
      <div className="flex h-12 items-center justify-between border-b px-4">
        <p className="font-semibold">Notifications</p>
        {unread.length > 0 && <Button variant="link" size="sm" onClick={() => markRead(unread.map((n) => n.id))}>Mark all read</Button>}
      </div>
      {data.length === 0 && <p className="px-4 py-6 text-center text-muted-foreground">Nothing needs your attention right now.</p>}
      <ul className={cn("p-1.5", data.length === 0 && "hidden")}>
        {data.map((n) => {
          const isRead = read.includes(n.id);
          return (
            <li key={n.id}>
              <Link href={n.href} onClick={() => { markRead([n.id]); setOpen(false); }} className="flex gap-3 rounded-lg px-2.5 py-2.5 hover:bg-raised">
                <span className={cn("mt-1.5 size-2 shrink-0 rounded-full", isRead ? "bg-transparent" : "bg-primary")} aria-hidden />
                <span className="min-w-0">
                  <span className={cn("block leading-snug", !isRead && "font-medium")}>{n.title}{!isRead && <span className="sr-only"> (unread)</span>}</span>
                  <span className="mt-0.5 block text-sm text-muted-foreground">{n.detail}</span>
                  <span className="mt-0.5 block text-sm text-subtle">{n.when}</span>
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </Popover>
  );
}
