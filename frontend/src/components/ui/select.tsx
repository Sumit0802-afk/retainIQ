"use client";

import { Check, ChevronDown } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Select as Primitive } from "radix-ui";
import { cn } from "@/lib/utils";

interface SelectProps<T extends string> {
  value: T;
  onValueChange: (value: T) => void;
  options: readonly { value: T; label: string }[];
  icon?: LucideIcon;
  className?: string;
  id?: string;
  "aria-label"?: string;
  "aria-invalid"?: boolean;
  "aria-describedby"?: string;
}

export function Select<T extends string>({ value, onValueChange, options, icon: Icon, className, ...aria }: SelectProps<T>) {
  return (
    <Primitive.Root value={value} onValueChange={(next) => onValueChange(next as T)}>
      <Primitive.Trigger
        {...aria}
        className={cn(
          "inline-flex h-9 min-w-0 pointer-coarse:h-10 items-center gap-2 rounded-lg border border-border-strong bg-transparent px-3 transition-colors hover:bg-raised aria-invalid:border-critical",
          className,
        )}
      >
        {Icon && <Icon className="size-4 shrink-0 text-subtle" aria-hidden />}
        <span className="truncate"><Primitive.Value placeholder="Choose" /></span>
        <ChevronDown className="ml-auto size-4 shrink-0 text-subtle" aria-hidden />
      </Primitive.Trigger>
      <Primitive.Portal>
        <Primitive.Content position="popper" sideOffset={6} className="z-60 max-h-72 min-w-(--radix-select-trigger-width) overflow-hidden rounded-lg border border-border-strong bg-card shadow-float data-[state=open]:animate-in data-[state=open]:fade-in-0">
          <Primitive.Viewport className="p-1">
            {options.map((option) => (
              <Primitive.Item key={option.value} value={option.value} className="flex cursor-pointer items-center gap-2 rounded-md py-1.5 pl-2.5 pointer-coarse:py-2.5 pr-8 outline-none data-highlighted:bg-raised relative">
                <Primitive.ItemText>{option.label}</Primitive.ItemText>
                <Primitive.ItemIndicator className="absolute right-2.5"><Check className="size-4 text-primary-text" /></Primitive.ItemIndicator>
              </Primitive.Item>
            ))}
          </Primitive.Viewport>
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  );
}
