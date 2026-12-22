"use client";

import { useId, useState, type ComponentProps, type ReactNode } from "react";
import { Eye, EyeOff, LockKeyhole } from "lucide-react";
import { passwordRules } from "@/lib/password";
import { cn } from "@/lib/utils";

interface AuthFieldProps {
  label: string;
  error?: string;
  hint?: ReactNode;
  icon?: ReactNode;
  className?: string;
  children: (field: { id: string; "aria-invalid"?: boolean; "aria-describedby"?: string }) => ReactNode;
}

export function AuthField({ label, error, hint, icon, className, children }: AuthFieldProps) {
  const id = useId();
  return (
    <div className={cn("min-w-0", className)}>
      <label htmlFor={id} className="mb-1.5 block text-sm font-semibold">{label}</label>
      <div className="login-field" data-invalid={Boolean(error)}>
        {icon}
        {children({ id, "aria-invalid": error ? true : undefined, "aria-describedby": error || hint ? `${id}-note` : undefined })}
      </div>
      {(error || hint) && <p id={`${id}-note`} className={cn("mt-1.5 text-sm", error ? "text-critical" : "text-[var(--soft-ink)]")}>{error ?? hint}</p>}
    </div>
  );
}

export function PasswordField({ label, error, className, icon = true, ...input }: { label: string; error?: string; icon?: boolean } & Omit<ComponentProps<"input">, "type">) {
  const [visible, setVisible] = useState(false);
  return (
    <AuthField label={label} error={error} className={className} icon={icon && <LockKeyhole aria-hidden />}>
      {(field) => (
        <>
          <input type={visible ? "text" : "password"} maxLength={128} {...field} {...input} />
          <button type="button" aria-label={visible ? "Hide password" : "Show password"} onClick={() => setVisible(!visible)} className="login-round">
            {visible ? <EyeOff className="size-4" aria-hidden /> : <Eye className="size-4" aria-hidden />}
          </button>
        </>
      )}
    </AuthField>
  );
}

const STRENGTHS = [
  { label: "Weak", color: "var(--critical)" }, { label: "Weak", color: "var(--critical)" }, { label: "Fair", color: "var(--serious)" },
  { label: "Almost there", color: "var(--warning)" }, { label: "Strong", color: "var(--good)" },
];

/** Fills up as the rules are met, and names what is still missing. */
export function PasswordStrength({ password, personal }: { password: string; personal?: string[] }) {
  const rules = passwordRules(password, personal);
  const missing = rules.filter((rule) => !rule.met);
  const level = password ? Math.max(0, 4 - missing.length) : 0;
  const { label, color } = STRENGTHS[level];
  return (
    <div aria-live="polite" className="text-sm text-[var(--soft-ink)]">
      <div className="flex gap-1.5" aria-hidden>
        {[0, 1, 2, 3].map((i) => <span key={i} className="login-meter" style={{ background: password && i < Math.max(1, level) ? color : undefined }} />)}
      </div>
      <p className="mt-1.5">{password ? <><span className="font-semibold text-[var(--ink)]">{label}.</span>{missing.length > 0 && ` Add ${missing.map((rule) => rule.label).join(", ")}.`}</> : "Use 8 or more characters with small and capital letters, a number and a symbol."}</p>
    </div>
  );
}

export function CheckRow({ error, children, ...input }: { error?: string; children: ReactNode } & ComponentProps<"input">) {
  return (
    <label className="flex cursor-pointer items-center gap-2.5 text-sm">
      <input type="checkbox" className={cn("login-check", error && "login-check-missing")} aria-invalid={error ? true : undefined} {...input} />
      <span>{children}</span>
    </label>
  );
}

/** One real input under six boxes, so pasting, autofill and screen readers all work. */
export function CodeInput({ value, onChange, invalid, label = "Six-digit code" }: { value: string; onChange: (value: string) => void; invalid?: boolean; label?: string }) {
  return (
    <div className="login-code" data-invalid={invalid}>
      {[0, 1, 2, 3, 4, 5].map((i) => <span key={i} aria-hidden data-next={i === Math.min(value.length, 5)}>{value[i] ?? ""}</span>)}
      <input aria-label={label} aria-invalid={invalid || undefined} inputMode="numeric" autoComplete="one-time-code" autoFocus value={value} onChange={(e) => onChange(e.target.value.replace(/\D/g, "").slice(0, 6))} />
    </div>
  );
}

export function StepHeader({ label, title, children }: { label: string; title: string; children?: ReactNode }) {
  return (
    <div>
      <p className="text-xs font-bold tracking-[0.24em] text-[var(--link)]">{label}</p>
      <h1 className="mt-1.5 text-3xl font-bold tracking-[-0.02em]">{title}</h1>
      {children && <p className="mt-1.5 text-[var(--soft-ink)]">{children}</p>}
    </div>
  );
}

export const FormError = ({ children }: { children?: string }) => (children ? <p role="alert" className="login-note py-3 text-sm font-medium text-critical">{children}</p> : null);

export function MainButton({ busy, children, ...props }: { busy?: boolean } & ComponentProps<"button">) {
  return <button disabled={busy || props.disabled} {...props} className="login-submit login-submit-fixed">{busy && <span className="login-spinner" aria-hidden />}{children}</button>;
}

export const messageOf = (error: unknown) => (error instanceof Error ? error.message : "Something went wrong. Try again.");
