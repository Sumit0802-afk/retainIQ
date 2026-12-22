"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, CircleCheck, Mail } from "lucide-react";
import { z } from "zod";
import { isStrong } from "@/lib/password";
import { checkReset, forgotPassword, resetPassword } from "@/services/account";
import type { CodeSent } from "@/types";
import { CodeStep } from "./code-step";
import { AuthField, FormError, MainButton, PasswordField, PasswordStrength, StepHeader, messageOf } from "./fields";

type Step = { name: "email" } | { name: "code"; sent: CodeSent } | { name: "checking" } | { name: "password"; token: string } | { name: "done" };

const back = <Link href="/login" className="login-link inline-flex items-center gap-2 justify-self-start text-sm"><ArrowLeft className="size-4" aria-hidden />Back to sign in</Link>;

function NewPassword({ token, onDone }: { token: string; onDone: () => void }) {
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  async function save() {
    if (!isStrong(password)) return setError("Choose a stronger password.");
    if (password !== confirm) return setError("The two passwords don't match.");
    setBusy(true);
    try {
      await resetPassword(token, password);
      onDone();
    } catch (reason) {
      setError(messageOf(reason));
      setBusy(false);
    }
  }
  return (
    <form noValidate className="grid gap-4" onSubmit={(event) => { event.preventDefault(); void save(); }}>
      <StepHeader label="LAST STEP" title="Choose a new password">Every device that is signed in now will be signed out.</StepHeader>
      <FormError>{error}</FormError>
      <PasswordField label="New password" autoComplete="new-password" autoFocus value={password} onChange={(e) => setPassword(e.target.value)} />
      <PasswordField label="Confirm new password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
      <PasswordStrength password={password} />
      <MainButton busy={busy}>SAVE PASSWORD</MainButton>
    </form>
  );
}

/** Forgot password, from the email to the new password. The link in the email starts at the last step. */
export function PasswordReset() {
  const router = useRouter();
  const [linkToken] = useState(() => new URLSearchParams(window.location.search).get("token"));
  const [step, setStep] = useState<Step>(linkToken ? { name: "checking" } : { name: "email" });
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!linkToken) return;
    // The link works once, so it doesn't stay in the address bar or the history.
    window.history.replaceState(null, "", "/reset-password");
    checkReset({ token: linkToken }).then((token) => setStep({ name: "password", token }), (reason: unknown) => { setError(messageOf(reason)); setStep({ name: "email" }); });
  }, [linkToken]);

  async function send() {
    if (!z.email().safeParse(email.trim()).success) return setError("Enter a valid email address, like name@company.com.");
    setBusy(true);
    setError(undefined);
    try {
      setStep({ name: "code", sent: await forgotPassword(email.trim()) });
    } catch (reason) {
      setError(messageOf(reason));
    }
    setBusy(false);
  }

  if (step.name === "checking") return <p role="status" className="text-[var(--soft-ink)]">Checking your link</p>;
  if (step.name === "password") return <NewPassword token={step.token} onDone={() => setStep({ name: "done" })} />;
  if (step.name === "done") {
    return (
      <div className="grid justify-items-start gap-5">
        <CircleCheck className="login-success size-14 text-good" aria-hidden />
        <StepHeader label="ALL SET" title="Password changed">Sign in with your new password.</StepHeader>
        <MainButton type="button" autoFocus onClick={() => router.push("/login")}>GO TO SIGN IN</MainButton>
      </div>
    );
  }
  if (step.name === "code") {
    const { sent } = step;
    return (
      <CodeStep label="PASSWORD HELP" title="Check your email" maybe sent={sent} button="CONTINUE" onCode={async (code) => setStep({ name: "password", token: await checkReset({ email: sent.email, code }) })}
        onResend={async () => { const next = await forgotPassword(sent.email); setStep({ name: "code", sent: next }); return next; }}>{back}</CodeStep>
    );
  }
  return (
    <form noValidate className="grid gap-5" onSubmit={(event) => { event.preventDefault(); void send(); }}>
      <StepHeader label="PASSWORD HELP" title="Forgot your password?">Enter the email you signed up with. We&apos;ll send a code and a link.</StepHeader>
      <FormError>{error}</FormError>
      <AuthField label="Email" icon={<Mail aria-hidden />}>
        {(field) => <input type="email" autoComplete="email" autoFocus placeholder="name@company.com" value={email} onChange={(e) => setEmail(e.target.value)} {...field} />}
      </AuthField>
      <MainButton busy={busy}>SEND CODE</MainButton>
      {back}
    </form>
  );
}
