"use client";

import type { ReactNode } from "react";
import { Popover as Primitive } from "radix-ui";
import { cn } from "@/lib/utils";

interface PopoverProps {
  trigger: ReactNode;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  className?: string;
  children: ReactNode;
}

export function Popover({ trigger, open, onOpenChange, className, children }: PopoverProps) {
  return (
    <Primitive.Root open={open} onOpenChange={onOpenChange}>
      <Primitive.Trigger asChild>{trigger}</Primitive.Trigger>
      <Primitive.Portal>
        <Primitive.Content align="end" sideOffset={8} collisionPadding={12} className={cn("z-60 w-80 max-w-[calc(100vw-1.5rem)] rounded-xl border border-border-strong bg-card shadow-float outline-none data-[state=open]:animate-in data-[state=open]:fade-in-0", className)}>
          {children}
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  );
}
