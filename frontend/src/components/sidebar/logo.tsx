import Image from "next/image";

/** The RetainIQ mark, cut from public/retainiq-logo.png without its wordmark. */
export function LogoMark({ className }: { className?: string }) {
  return <Image src="/logo-mark.png" alt="" width={256} height={256} className={className} priority />;
}
