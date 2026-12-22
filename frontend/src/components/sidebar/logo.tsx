import Image from "next/image";
import { cn } from "@/lib/utils";

/** The RetainIQ mark, cut from public/retainiq-logo.png without its wordmark. */
export function LogoMark({ className }: { className?: string }) {
  return <Image src="/logo-mark.png" alt="" width={256} height={256} className={cn("logo-mark", className)} priority />;
}
