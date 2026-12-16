import { cn, initials } from "@/lib/utils";

export function Avatar({ name, large }: { name: string; large?: boolean }) {
  return (
    <span aria-hidden className={cn("flex shrink-0 items-center justify-center rounded-full bg-primary-soft font-semibold text-primary-text", large ? "size-12 text-lg" : "size-8 text-[0.8125rem]")}>
      {initials(name)}
    </span>
  );
}
