export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="4 5 24 23" className={className} aria-hidden>
      <path d="M6 17.5 16 7l10 10.5v4L16 11.800 6 21.500z" fill="var(--primary)" />
      <path d="M11 21.300 16 16.200l5 5.100V26h-3.600v-3.200L16 21.400l-1.400 1.400V26H11z" fill="var(--accent)" />
    </svg>
  );
}
