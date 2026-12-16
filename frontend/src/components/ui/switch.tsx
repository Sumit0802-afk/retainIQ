"use client";

import { Switch as Primitive } from "radix-ui";

interface SwitchProps {
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  id?: string;
  "aria-describedby"?: string;
}

export function Switch(props: SwitchProps) {
  return (
    <Primitive.Root {...props} className="inline-flex h-5.5 w-10 shrink-0 items-center rounded-full border border-border-strong bg-raised p-0.5 transition-colors data-[state=checked]:border-primary-solid data-[state=checked]:bg-primary-solid">
      <Primitive.Thumb className="size-4 rounded-full bg-subtle transition-transform data-[state=checked]:translate-x-4.5 data-[state=checked]:bg-white" />
    </Primitive.Root>
  );
}
