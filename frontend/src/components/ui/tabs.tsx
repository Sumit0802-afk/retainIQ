"use client";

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
  return (
    <Primitive.List aria-label={label} className={cn("scroll-slim flex gap-6 overflow-x-auto overflow-y-hidden border-b", className)}>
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
          className="h-7 rounded-md px-2.5 text-sm text-muted-foreground transition-colors hover:text-foreground aria-pressed:bg-raised aria-pressed:font-medium aria-pressed:text-foreground"
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
