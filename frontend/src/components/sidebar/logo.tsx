import { useId } from "react";

/** The RetainIQ mark: an R with rising bars, circled by a growth arc. */
export function LogoMark({ className }: { className?: string }) {
  const id = useId();
  return (
    <svg viewBox="2.5 4.5 27 23" className={className} aria-hidden>
      <defs>
        <linearGradient id={`${id}-r`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#b3a6ff" />
          <stop offset="0.55" stopColor="#7269e3" />
          <stop offset="1" stopColor="#5b4fd6" />
        </linearGradient>
        <linearGradient id={`${id}-arc`} x1="0" y1="1" x2="1" y2="0">
          <stop offset="0" stopColor="#7269e3" />
          <stop offset="1" stopColor="#c9c2ff" />
        </linearGradient>
      </defs>
      <path
        fillRule="evenodd"
        fill={`url(#${id}-r)`}
        d="M8 5.5H17.5C21.6 5.5 24.2 8.2 24.2 11.8C24.2 14.6 22.6 16.8 20 17.6L25.2 26.5H20.4L15.7 18.1H12.2V26.5H8Z M12.2 9.2V14.5H17.3C19 14.5 20.1 13.4 20.1 11.85C20.1 10.3 19 9.2 17.3 9.2Z"
      />
      <g fill="var(--accent)">
        <rect x="13.1" y="12.1" width="1.4" height="1.9" rx="0.3" />
        <rect x="15.2" y="11" width="1.4" height="3" rx="0.3" />
        <rect x="17.3" y="10" width="1.4" height="4" rx="0.3" />
      </g>
      <path d="M3.5 22.5C10 20.6 19.5 16 26.6 8.4" fill="none" stroke={`url(#${id}-arc)`} strokeWidth="1.7" strokeLinecap="round" />
      <circle cx="27.4" cy="7.4" r="1.9" fill="var(--accent)" />
    </svg>
  );
}
