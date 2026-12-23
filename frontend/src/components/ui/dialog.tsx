"use client";

import type { ReactNode } from "react";
import { X } from "lucide-react";
import { Dialog as Primitive } from "radix-ui";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface DialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  /** Use "sheet" for a side panel and "dialog" for a centred window. */
  kind?: "dialog" | "sheet-left" | "sheet-right";
  className?: string;
  hideHeader?: boolean;
  children: ReactNode;
}

const shapes = {
  dialog:
    "left-1/2 top-1/2 max-h-[calc(100dvh-2rem)] w-[calc(100vw-2rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-xl border border-border-strong data-[state=open]:zoom-in-98",
  "sheet-left": "inset-y-0 left-0 w-72 max-w-[85vw] border-r data-[state=open]:slide-in-from-left",
  "sheet-right": "inset-y-0 right-0 w-full max-w-md border-l data-[state=open]:slide-in-from-right",
};

export function Dialog({ open, onOpenChange, title, description, kind = "dialog", className, hideHeader, children }: DialogProps) {
  return (
    <Primitive.Root open={open} onOpenChange={onOpenChange}>
      <Primitive.Portal>
        <Primitive.Overlay className="fixed inset-0 z-50 bg-overlay data-[state=open]:animate-in data-[state=open]:fade-in-0" />
        <Primitive.Content
          {...(description ? {} : { "aria-describedby": undefined })}
          className={cn("fixed z-50 flex flex-col overflow-hidden bg-card shadow-float outline-none duration-200 data-[state=open]:animate-in data-[state=open]:fade-in-0", shapes[kind], className)}
        >
          <div className={cn("flex items-start justify-between gap-4 border-b px-5 py-4", hideHeader && "sr-only")}>
            <div>
              <Primitive.Title className="text-lg font-semibold leading-snug">{title}</Primitive.Title>
              {description && <Primitive.Description className="mt-0.5 text-sm text-subtle">{description}</Primitive.Description>}
            </div>
            {!hideHeader && (
              <Primitive.Close asChild>
                <Button variant="ghost" size="icon-sm" aria-label="Close" className="-mr-2 -mt-1"><X /></Button>
              </Primitive.Close>
            )}
          </div>
          {children}
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  );
}

export function DialogBody({ className, children }: { className?: string; children: ReactNode }) {
  return <div className={cn("scroll-slim min-h-0 flex-1 overflow-y-auto px-5 py-4", className)}>{children}</div>;
}

export function DialogFooter({ className, children }: { className?: string; children: ReactNode }) {
  return <div className={cn("flex flex-wrap items-center justify-end gap-2 border-t px-5 py-3 max-sm:*:flex-1", className)}>{children}</div>;
}
