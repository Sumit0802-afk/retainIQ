"use client";

import type { ReactNode } from "react";
import { DropdownMenu as Primitive } from "radix-ui";
import { cn } from "@/lib/utils";

interface MenuProps {
  trigger: ReactNode;
  align?: "start" | "end";
  side?: "top" | "bottom";
  children: ReactNode;
}

export function Menu({ trigger, align = "end", side = "bottom", children }: MenuProps) {
  return (
    <Primitive.Root>
      <Primitive.Trigger asChild>{trigger}</Primitive.Trigger>
      <Primitive.Portal>
        <Primitive.Content align={align} side={side} sideOffset={6} className="z-60 min-w-48 rounded-lg border border-border-strong bg-card p-1 shadow-float data-[state=open]:animate-in data-[state=open]:fade-in-0">
          {children}
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  );
}

export function MenuItem({ onSelect, danger, asChild, children }: { onSelect?: () => void; danger?: boolean; asChild?: boolean; children: ReactNode }) {
  return (
    <Primitive.Item
      asChild={asChild}
      onSelect={onSelect}
      className={cn("flex items-center gap-2.5 rounded-md px-2.5 py-1.5 outline-none pointer-coarse:py-2.5 data-highlighted:bg-raised [&_svg]:size-4 [&_svg]:text-subtle", danger && "text-critical [&_svg]:text-critical")}
    >
      {children}
    </Primitive.Item>
  );
}

export const MenuSeparator = () => <Primitive.Separator className="-mx-1 my-1 h-px bg-border" />;
