"use client";

import { useState } from "react";
import Link from "next/link";
import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeft, KeyRound, Mail, UserRound } from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useResource } from "@/hooks/use-resource";
import { startAway } from "@/lib/welcome";
import { getAuthOptions, login, loginWithCode, loginWithTwoFactor, resendVerification, sendLoginCode, verifyEmail } from "@/services/account";
import { API_URL } from "@/services/client";
import type { CodeSent, LoginResult } from "@/types";
import { CodeStep } from "./code-step";
import { AuthField, CheckRow, FormError, MainButton, PasswordField, StepHeader, messageOf } from "./fields";
import { ShyButton } from "./shy-button";

const schema = z.object({
  identifier: z.string().trim().min(3, "Enter your email, username or mobile number."),
  password: z.string().min(1, "Enter your password."),
  remember: z.boolean(),
});

type LoginValues = z.infer<typeof schema>;
type Step = { name: "password"; notice?: string } | { name: "email" } | { name: "code"; sent: CodeSent; afterPassword?: boolean } | { name: "verify"; sent: CodeSent } | { name: "two-factor" };

const OAUTH_ERRORS: Record<string, string> = {
  cancelled: "That sign-in was cancelled or took too long. Try again.",
  no_email: "That account has no confirmed email, so it can't be used here.",
  failed: "That sign-in didn't work. Try again, or use your password.",
};

/** Only providers that are set up on the server get a button. */
function OtherWays({ onEmailCode }: { onEmailCode: () => void }) {
  const options = useResource(getAuthOptions, undefined).data;
  const providers = [{ id: "google", name: "Google", on: options?.google }, { id: "github", name: "GitHub", on: options?.github }].filter((p) => p.on);
  if (!options || (options.email === "off" && !providers.length)) return null;
  return (
    <div className="grid gap-3">
      <p className="login-or">or</p>
      <div className="flex flex-wrap gap-3">
        {options.email !== "off" && <button type="button" onClick={onEmailCode} className="login-soft"><Mail className="size-4" aria-hidden />Email me a code</button>}
        {providers.map((p) => <a key={p.id} href={`${API_URL}/auth/oauth/${p.id}`} onClick={startAway} className="login-soft">Continue with {p.name}</a>)}
      </div>
    </div>
  );
}

function BackLink({ onClick }: { onClick: () => void }) {
  return <button type="button" onClick={onClick} className="login-link inline-flex items-center gap-2 justify-self-start text-sm"><ArrowLeft className="size-4" aria-hidden />Back to sign in</button>;
}

function EmailStep({ start, onSent, onBack }: { start: string; onSent: (sent: CodeSent) => void; onBack: () => void }) {
  const [email, setEmail] = useState(start.includes("@") ? start : "");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  async function send() {
    if (!z.email().safeParse(email.trim()).success) return setError("Enter a valid email address, like name@company.com.");
    setBusy(true);
    try {
      onSent(await sendLoginCode(email.trim()));
    } catch (reason) {
      setError(messageOf(reason));
      setBusy(false);
    }
  }
  return (
    <form noValidate className="grid gap-5" onSubmit={(event) => { event.preventDefault(); void send(); }}>
      <StepHeader label="NO PASSWORD NEEDED" title="Sign in by email">We&apos;ll send you a six-digit code.</StepHeader>
      <AuthField label="Email" error={error} icon={<Mail aria-hidden />}>
        {(field) => <input type="email" autoComplete="email" autoFocus placeholder="name@company.com" value={email} onChange={(e) => setEmail(e.target.value)} {...field} />}
      </AuthField>
      <MainButton busy={busy}>SEND CODE</MainButton>
      <BackLink onClick={onBack} />
    </form>
  );
}

function TwoFactorStep({ onBack }: { onBack: () => void }) {
  const [code, setCode] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  async function check() {
    setBusy(true);
    try {
      await loginWithTwoFactor(code);
    } catch (reason) {
      setError(messageOf(reason));
      setBusy(false);
    }
  }
  return (
    <form className="grid gap-5" onSubmit={(event) => { event.preventDefault(); void check(); }}>
      <StepHeader label="TWO-STEP LOGIN" title="One more step">Enter the code from your authenticator app, or one of your recovery codes.</StepHeader>
      <FormError>{error}</FormError>
      <AuthField label="Code" icon={<KeyRound aria-hidden />}>
        {(field) => <input autoFocus autoComplete="one-time-code" maxLength={20} placeholder="123456" value={code} onChange={(e) => setCode(e.target.value)} {...field} />}
      </AuthField>
      <MainButton busy={busy} disabled={code.trim().length < 6}>CONTINUE</MainButton>
      <BackLink onClick={onBack} />
    </form>
  );
}

/** Only signs in. The app shell then opens the page the person wanted. */
export function LoginForm() {
  const [step, setStep] = useState<Step>(() => {
    const params = new URLSearchParams(window.location.search);
    return params.get("step") === "two-factor" ? { name: "two-factor" } : { name: "password" };
  });
  const [oauthError] = useState(() => OAUTH_ERRORS[new URLSearchParams(window.location.search).get("error") ?? ""]);
  const { register, handleSubmit, setError, setFocus, resetField, getValues, formState: { errors, isSubmitting, isSubmitted } } = useForm<LoginValues>({
    resolver: zodResolver(schema), defaultValues: { identifier: "", password: "", remember: false },
  });
  const back = (notice?: string) => setStep({ name: "password", notice });

  function follow(result: LoginResult) {
    if (result.step === "two_factor") setStep({ name: "two-factor" });
    if (result.step === "email_code" && result.verify) setStep({ name: "code", sent: result.verify, afterPassword: true });
    if (result.step === "verify_email" && result.verify) setStep({ name: "verify", sent: result.verify });
  }

  async function submit({ identifier, password, remember }: LoginValues) {
    try {
      follow(await login(identifier, password, remember));
    } catch (error) {
      resetField("password");
      setError("root", { message: messageOf(error) });
      setFocus("password");
    }
  }

  if (step.name === "two-factor") return <TwoFactorStep onBack={() => back()} />;
  if (step.name === "email") return <EmailStep start={getValues("identifier")} onSent={(sent) => setStep({ name: "code", sent })} onBack={() => back()} />;
  if (step.name === "code") {
    const { sent: { email }, afterPassword } = step;
    return (
      <CodeStep key="code" label={afterPassword ? "STEP 2 OF 2" : "NO PASSWORD NEEDED"} title="Check your email" maybe={!afterPassword} sent={step.sent} button="SIGN IN" onCode={async (code) => follow(await loginWithCode(email, code, getValues("remember")))}
        onResend={async () => { const sent = await sendLoginCode(email); setStep({ name: "code", sent, afterPassword }); return sent; }}><BackLink onClick={() => back()} /></CodeStep>
    );
  }
  if (step.name === "verify") {
    const { email } = step.sent;
    return (
      <CodeStep key="verify" label="ONE THING LEFT" title="Confirm your email" sent={step.sent} button="CONFIRM EMAIL" onCode={async (code) => { await verifyEmail(email, code); back("Your email is confirmed. Sign in to continue."); }}
        onResend={async () => { const sent = await resendVerification(email); setStep({ name: "verify", sent }); return sent; }}><BackLink onClick={() => back()} /></CodeStep>
    );
  }

  return (
    <form method="post" noValidate onSubmit={handleSubmit(submit)} className="grid gap-4">
      <StepHeader label="AUTHENTICATION" title="Welcome Back">Your secure workspace is just one step away.</StepHeader>
      {step.notice && <p role="status" className="login-note py-3 text-sm font-medium text-good">{step.notice}</p>}
      <FormError>{errors.root?.message ?? (isSubmitted ? undefined : oauthError)}</FormError>
      <AuthField label="Email, username or mobile" error={errors.identifier?.message} icon={<UserRound aria-hidden />}>
        {(field) => <input autoComplete="username" autoCapitalize="none" spellCheck={false} placeholder="name@company.com" {...field} {...register("identifier")} />}
      </AuthField>
      <PasswordField label="Password" error={errors.password?.message} autoComplete="current-password" placeholder="Your password" {...register("password")} />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <CheckRow {...register("remember")}>Keep me signed in</CheckRow>
        <Link href="/forgot-password" className="login-link text-xs tracking-[0.08em]">FORGOT PASSWORD?</Link>
      </div>
      <ShyButton disabled={isSubmitting}>{isSubmitting && <span className="login-spinner" aria-hidden />}{isSubmitting ? "SIGNING IN" : "SIGN IN"}</ShyButton>
      <OtherWays onEmailCode={() => setStep({ name: "email" })} />
    </form>
  );
}
