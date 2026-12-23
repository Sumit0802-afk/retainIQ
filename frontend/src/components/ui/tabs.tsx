"use client";

import { useEffect, useRef } from "react";
import { Tabs as Primitive } from "radix-ui";
import { cn } from "@/lib/utils";

interface TabListProps<T extends string> {
  items: readonly { value: T; label: string }[];
  label: string;
  className?: string;
}

export const Tabs = Primitive.Root;
export const TabPanel = Primitive.Content;

export function TabList<T extends string>({ items, label, className }: TabListProps<T>) {
  const list = useRef<HTMLDivElement>(null);
  const shown = useRef<string>(undefined);
  // On a phone the chosen tab can be past the edge. It moves into view once, and then the person can scroll freely.
  useEffect(() => {
    const box = list.current;
    const active = box?.querySelector<HTMLElement>("[data-state=active]");
    if (!box || !active || shown.current === active.id) return;
    shown.current = active.id;
    box.scrollLeft += active.getBoundingClientRect().left - box.getBoundingClientRect().left - (box.clientWidth - active.offsetWidth) / 2;
  });
  return (
    <Primitive.List ref={list} aria-label={label} className={cn("scroll-slim scroll-more flex gap-6 overflow-x-auto overflow-y-hidden border-b", className)}>
      {items.map((item) => (
        <Primitive.Trigger
          key={item.value}
          value={item.value}
          className="-mb-px whitespace-nowrap border-b-2 border-transparent pb-2.5 pt-1 font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-offset-[-2px] data-[state=active]:border-primary data-[state=active]:text-foreground"
        >
          {item.label}
        </Primitive.Trigger>
      ))}
    </Primitive.List>
  );
}

interface SegmentedProps<T extends string> {
  value: T;
  onValueChange: (value: T) => void;
  options: readonly { value: T; label: string }[];
  label: string;
}

/** A compact switch between two or three views of the same content. */
export function Segmented<T extends string>({ value, onValueChange, options, label }: SegmentedProps<T>) {
  return (
    <div role="group" aria-label={label} className="inline-flex rounded-lg bg-background/70 p-0.5">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={option.value === value}
          onClick={() => onValueChange(option.value)}
          className="h-7 rounded-md px-2.5 text-sm pointer-coarse:h-9 text-muted-foreground transition-colors hover:text-foreground aria-pressed:bg-raised aria-pressed:font-medium aria-pressed:text-foreground"
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
