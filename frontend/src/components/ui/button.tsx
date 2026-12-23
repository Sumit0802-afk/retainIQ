import type { ComponentProps } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { Slot } from "radix-ui";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-lg font-medium transition-colors disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        primary: "bg-primary-solid text-white hover:bg-primary-solid-hover",
        outline: "border border-border-strong bg-transparent text-foreground hover:bg-raised",
        ghost: "text-muted-foreground hover:bg-raised hover:text-foreground",
        danger: "border border-critical/50 text-critical hover:bg-critical/10",
        link: "h-auto! rounded-sm px-0! pointer-coarse:min-h-9 text-primary-text hover:underline underline-offset-4",
      },
      // Fingers need more room than a mouse.
      size: { md: "h-9 px-3.5 text-[0.9375rem] pointer-coarse:h-10", sm: "h-8 px-3 text-sm pointer-coarse:h-9", icon: "size-9 pointer-coarse:size-10", "icon-sm": "size-8 pointer-coarse:size-9" },
    },
    defaultVariants: { variant: "primary", size: "md" },
  },
);

interface ButtonProps extends ComponentProps<"button">, VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

export function Button({ className, variant, size, asChild, type = "button", ...props }: ButtonProps) {
  if (asChild) return <Slot.Root className={cn(buttonVariants({ variant, size }), className)} {...props} />;
  return <button type={type} className={cn(buttonVariants({ variant, size }), className)} {...props} />;
}
