"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useResource } from "@/hooks/use-resource";
import { getAuthOptions } from "@/services/account";
import type { CodeSent } from "@/types";
import { CodeInput, FormError, MainButton, StepHeader, messageOf } from "./fields";

interface CodeStepProps {
  label: string;
  title: string;
  sent: CodeSent;
  button: string;
  /** Says "if there is an account" where the server won't reveal whether one exists. */
  maybe?: boolean;
  onCode: (code: string) => Promise<unknown>;
  onResend: () => Promise<CodeSent>;
  children?: ReactNode;
}

const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;

/** Asks for the six digits, with the time left and a way to get a new code. */
export function CodeStep({ label, title, sent, button, maybe, onCode, onResend, children }: CodeStepProps) {
  const options = useResource(getAuthOptions, undefined).data;
  const [code, setCode] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [times, setTimes] = useState({ expires: sent.expiresIn, resend: sent.resendIn });

  useEffect(() => {
    const started = Date.now();
    const { expires, resend } = { expires: sent.expiresIn, resend: sent.resendIn };
    const timer = setInterval(() => {
      const passed = Math.floor((Date.now() - started) / 1000);
      setTimes({ expires: Math.max(0, expires - passed), resend: Math.max(0, resend - passed) });
    }, 1000);
    return () => clearInterval(timer);
  }, [sent]);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError(undefined);
    try {
      await action();
    } catch (reason) {
      setCode("");
      setError(messageOf(reason));
    }
    setBusy(false);
  }

  return (
    <form className="grid gap-5" onSubmit={(event) => { event.preventDefault(); if (code.length === 6) void run(() => onCode(code)); else setError("Enter all six digits."); }}>
      <StepHeader label={label} title={title}>
        {maybe ? "If this email has an account, a six-digit code is on its way to " : "Enter the six-digit code sent to "}<strong className="break-all text-[var(--ink)]">{sent.email}</strong>.
      </StepHeader>
      {options?.email === "console" && <p className="login-note py-3 text-sm">Email isn&apos;t set up on this computer yet. Your code is in the window named <strong>RetainIQ API</strong>, in the taskbar.</p>}
      {options?.email === "email" && <p className="text-sm text-[var(--soft-ink)]">Not in your inbox? Look in Spam, and choose &quot;Not spam&quot; so the next one arrives normally.</p>}
      <FormError>{error}</FormError>
      <CodeInput value={code} onChange={setCode} invalid={Boolean(error)} />
      <MainButton busy={busy} disabled={times.expires === 0}>{button}</MainButton>
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-[var(--soft-ink)]">
        <span role="timer">{times.expires ? `Code expires in ${clock(times.expires)}` : "This code has expired."}</span>
        <button type="button" disabled={busy || times.resend > 0} className="login-link disabled:opacity-60" onClick={() => void run(onResend)}>{times.resend ? `Send again in ${clock(times.resend)}` : "Send a new code"}</button>
      </div>
      {children}
    </form>
  );
}
