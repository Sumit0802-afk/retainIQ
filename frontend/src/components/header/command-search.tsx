"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Command } from "cmdk";
import { Search } from "lucide-react";
import { Avatar } from "@/components/customers/avatar";
import { NAV_ITEMS } from "@/components/sidebar/navigation";
import { Dialog } from "@/components/ui/dialog";
import { useResource } from "@/hooks/use-resource";
import { getCustomers } from "@/services/customers";

const itemClass = "flex cursor-pointer items-center gap-3 rounded-lg px-3 py-2 data-[selected=true]:bg-raised";
const groupClass = "[&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:pb-1 [&_[cmdk-group-heading]]:pt-3 [&_[cmdk-group-heading]]:text-sm [&_[cmdk-group-heading]]:text-subtle";

function SearchResults({ onClose }: { onClose: () => void }) {
  const router = useRouter();
  const [term, setTerm] = useState("");
  const customers = useResource(getCustomers, { search: term, pageSize: 6 });
  const needle = term.trim().toLowerCase();
  const pages = NAV_ITEMS.filter((item) => item.label.toLowerCase().includes(needle));
  const people = needle ? (customers.data?.rows ?? []) : [];

  function go(href: string) {
    onClose();
    router.push(href);
  }

  return (
    <Command shouldFilter={false} label="Search customers and pages">
      <div className="flex items-center gap-3 border-b px-4">
        <Search className="size-4 text-subtle" aria-hidden />
        <Command.Input autoFocus maxLength={100} value={term} onValueChange={setTerm} placeholder="Type a name, company, customer ID or page" className="h-13 w-full bg-transparent text-base outline-none placeholder:text-subtle" />
      </div>
      <Command.List className="scroll-slim max-h-[min(24rem,60dvh)] overflow-y-auto p-2">
        {!customers.refreshing && !customers.loading && people.length === 0 && pages.length === 0 && (
          <p className="px-3 py-8 text-center text-muted-foreground">Nothing matches “{term}”. Check the spelling or try a company name.</p>
        )}
        {people.length > 0 && (
          <Command.Group heading="Customers" className={groupClass}>
            {people.map((c) => (
              <Command.Item key={c.id} value={c.id} onSelect={() => go(`/customers/${c.id}`)} className={itemClass}>
                <Avatar name={c.name} />
                <span className="min-w-0"><span className="block truncate">{c.name}</span><span className="block truncate text-sm text-subtle">{c.company}, {c.plan} plan</span></span>
              </Command.Item>
            ))}
            {(customers.data?.total ?? 0) > people.length && (
              <Command.Item value="all-results" onSelect={() => go(`/customers?search=${encodeURIComponent(term.trim())}`)} className={`${itemClass} text-primary-text`}>
                View all {customers.data?.total} matches
              </Command.Item>
            )}
          </Command.Group>
        )}
        {pages.length > 0 && (
          <Command.Group heading="Pages" className={groupClass}>
            {pages.map(({ href, label, icon: Icon }) => (
              <Command.Item key={href} value={href} onSelect={() => go(href)} className={itemClass}><Icon className="size-4 text-subtle" aria-hidden />{label}</Command.Item>
            ))}
          </Command.Group>
        )}
      </Command.List>
    </Command>
  );
}

export function CommandSearch({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="Search" hideHeader className="top-[12dvh] max-w-xl translate-y-0">
      <SearchResults onClose={() => onOpenChange(false)} />
    </Dialog>
  );
}
