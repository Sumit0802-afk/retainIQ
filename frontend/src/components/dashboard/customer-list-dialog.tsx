"use client";

import { useState } from "react";
import type { OpenList } from "@/components/dashboard/context";
import { CustomerTable } from "@/components/dashboard/customer-table";
import { Dialog } from "@/components/ui/dialog";
import { Segmented } from "@/components/ui/tabs";
import type { DashboardFilters } from "@/types/dashboard";

const SIDES = [{ value: "joined", label: "Joined" }, { value: "left", label: "Left" }] as const;

function ListBody({ open, filters, canEdit }: { open: OpenList; filters: DashboardFilters; canEdit: boolean }) {
  const [side, setSide] = useState<"joined" | "left">(open.list.view === "left" ? "left" : "joined");
  const list = open.joinedOrLeft ? { ...open.list, view: side } : open.list;
  return (
    <div className="scroll-slim min-h-0 flex-1 overflow-y-auto pt-4">
      <CustomerTable key={JSON.stringify(list)} filters={filters} list={list} name="customers" canEdit={canEdit} controls={open.joinedOrLeft && <Segmented label="Which customers" value={side} onValueChange={setSide} options={SIDES} />} />
    </div>
  );
}

/** The customers behind a chart, card or insight. */
export function CustomerListDialog({ open, filters, canEdit, onClose }: { open: OpenList | null; filters: DashboardFilters; canEdit: boolean; onClose: () => void }) {
  return (
    <Dialog open={open !== null} onOpenChange={(next) => !next && onClose()} title={open?.title ?? "Customers"} description={open?.description} className="max-w-6xl">
      {open && <ListBody open={open} filters={filters} canEdit={canEdit} />}
    </Dialog>
  );
}
