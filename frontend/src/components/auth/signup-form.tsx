"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { CircleCheck, Mail } from "lucide-react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { COUNTRIES, isMobileNumber } from "@/lib/countries";
import { isStrong } from "@/lib/password";
import { changeSignupContact, isUsernameFree, resendVerification, signUp, verifyEmail } from "@/services/account";
import { ApiError } from "@/services/client";
import type { CodeSent } from "@/types";
import { CodeStep } from "./code-step";
import { AuthField, CheckRow, FormError, MainButton, PasswordField, PasswordStrength, StepHeader, messageOf } from "./fields";

const USERNAME = /^[A-Za-z][A-Za-z0-9_.]{2,29}$/;
const personal = (values: { username?: string; email?: string }) => [values.username ?? "", (values.email ?? "").split("@")[0]];

const schema = z.object({
  name: z.string().trim().min(2, "Enter your full name.").max(60, "Keep your name under 60 characters."),
  username: z.string().trim().regex(USERNAME, "Use 3 to 30 letters, numbers, dots or underscores."),
  email: z.string().trim().pipe(z.email("Enter a valid email, like name@company.com.")),
  country: z.string(),
  mobile: z.string().trim(),
  password: z.string(),
  confirm: z.string(),
  terms: z.boolean().refine(Boolean, "Accept the terms to continue."),
  privacy: z.boolean().refine(Boolean, "Accept the privacy policy to continue."),
}).superRefine((v, context) => {
  const problem = (path: string, message: string) => context.addIssue({ code: "custom", path: [path], message });
  if (!isMobileNumber(codeOf(v.country), v.mobile)) problem("mobile", v.country === "IN" ? "Enter your 10-digit mobile number." : "Enter your number without the country code.");
  if (!isStrong(v.password, personal(v))) problem("password", "Choose a stronger password.");
  if (!v.confirm || v.confirm !== v.password) problem("confirm", "The two passwords don't match.");
});

type SignupValues = z.infer<typeof schema>;
const codeOf = (country: string) => COUNTRIES.find((c) => c.id === country)?.code ?? "+91";

/** Asks the server a moment after typing stops. */
function useUsernameCheck(username: string) {
  const [result, setResult] = useState<{ username: string; free: boolean }>();
  useEffect(() => {
    if (!USERNAME.test(username)) return;
    let current = true;
    const timer = setTimeout(() => void isUsernameFree(username).then((free) => current && setResult({ username, free }), () => undefined), 500);
    return () => { current = false; clearTimeout(timer); };
  }, [username]);
  return result?.username === username ? result.free : undefined;
}

function ChangeEmail({ sent, onChanged }: { sent: CodeSent; onChanged: (sent: CodeSent) => void }) {
  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState(sent.email);
  const [error, setError] = useState<string>();
  if (!sent.token) return null;
  if (!open) return <button type="button" onClick={() => setOpen(true)} className="login-link justify-self-start text-sm">Wrong email? Change it</button>;
  async function change() {
    if (!z.email().safeParse(email.trim()).success) return setError("Enter a valid email, like name@company.com.");
    try {
      onChanged(await changeSignupContact(sent.token!, email.trim()));
      setOpen(false);
    } catch (reason) {
      setError(messageOf(reason));
    }
  }
  return (
    <div className="grid gap-3">
      <AuthField label="Correct email" error={error} icon={<Mail aria-hidden />}>
        {(field) => <input type="email" autoFocus value={email} onChange={(e) => setEmail(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); void change(); } }} {...field} />}
      </AuthField>
      <button type="button" onClick={() => void change()} className="login-soft justify-self-start">Send a code to this email</button>
    </div>
  );
}

export function SignupForm() {
  const router = useRouter();
  const [sent, setSent] = useState<CodeSent>();
  const [created, setCreated] = useState(false);
  const { register, control, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<SignupValues>({
    resolver: zodResolver(schema), mode: "onTouched",
    defaultValues: { name: "", username: "", email: "", country: "IN", mobile: "", password: "", confirm: "", terms: false, privacy: false },
  });
  const [username, email, password] = useWatch({ control, name: ["username", "email", "password"] });
  const free = useUsernameCheck(username.trim());

  async function submit(v: SignupValues) {
    try {
      setSent(await signUp({ name: v.name, username: v.username, email: v.email, phone: codeOf(v.country) + v.mobile.replace(/[\s-]/g, ""), password: v.password }));
    } catch (error) {
      const field = error instanceof ApiError && (error.field === "email" || error.field === "username") ? error.field : "root";
      setError(field, { message: messageOf(error) }, { shouldFocus: true });
    }
  }

  if (created) {
    return (
      <div className="grid justify-items-start gap-5">
        <CircleCheck className="login-success size-14 text-good" aria-hidden />
        <StepHeader label="EMAIL CONFIRMED" title="Your account is ready">Sign in to open your new workspace.</StepHeader>
        <MainButton type="button" autoFocus onClick={() => { setCreated(false); setSent(undefined); router.push("/login"); }}>GO TO SIGN IN</MainButton>
      </div>
    );
  }
  if (sent) {
    return (
      <CodeStep label="STEP 2 OF 2" title="Confirm your email" sent={sent} button="CONFIRM EMAIL" onCode={async (code) => { await verifyEmail(sent.email, code); setCreated(true); }}
        onResend={async () => { const next = { ...(await resendVerification(sent.email)), token: null }; setSent(next); return next; }}>
        <ChangeEmail key={sent.email} sent={sent} onChanged={setSent} />
      </CodeStep>
    );
  }

  return (
    <form method="post" noValidate onSubmit={handleSubmit(submit)} className="login-compact grid gap-3.5">
      <StepHeader label="NEW WORKSPACE" title="Create Account" />
      <FormError>{errors.root?.message}</FormError>
      <div className="login-pair">
        <AuthField label="Full name" error={errors.name?.message}>{(field) => <input autoComplete="name" placeholder="Asha Rao" {...field} {...register("name")} />}</AuthField>
        <AuthField label="Username" error={errors.username?.message ?? (free === false ? "This username is taken. Try another one." : undefined)} hint={free ? <span className="text-good">This username is free.</span> : undefined}>
          {(field) => <input autoComplete="username" autoCapitalize="none" spellCheck={false} placeholder="asha.rao" {...field} {...register("username")} />}
        </AuthField>
      </div>
      <AuthField label="Email" error={errors.email?.message}>{(field) => <input type="email" autoComplete="email" placeholder="name@company.com" {...field} {...register("email")} />}</AuthField>
      <AuthField label="Mobile number" error={errors.mobile?.message}>
        {(field) => (
          <>
            <select aria-label="Country code" autoComplete="tel-country-code" className="login-country" {...register("country")}>
              {COUNTRIES.map((c) => <option key={c.id} value={c.id}>{c.id} {c.code}</option>)}
            </select>
            <input type="tel" autoComplete="tel-national" placeholder="98765 43210" {...field} {...register("mobile")} />
          </>
        )}
      </AuthField>
      <div className="login-pair">
        <PasswordField icon={false} label="Password" error={errors.password?.message} autoComplete="new-password" {...register("password", { deps: ["confirm"] })} />
        <PasswordField icon={false} label="Confirm password" error={errors.confirm?.message} autoComplete="new-password" {...register("confirm")} />
      </div>
      <PasswordStrength password={password} personal={personal({ username, email })} />
      <div className="grid gap-2">
        <CheckRow error={errors.terms?.message} {...register("terms")}>I accept the <Link href="/terms" target="_blank" className="login-link">Terms &amp; Conditions</Link></CheckRow>
        <CheckRow error={errors.privacy?.message} {...register("privacy")}>I agree to the <Link href="/privacy" target="_blank" className="login-link">Privacy Policy</Link></CheckRow>
        {(errors.terms || errors.privacy) && <p className="text-sm text-critical">{errors.terms?.message ?? errors.privacy?.message}</p>}
      </div>
      <MainButton busy={isSubmitting} disabled={free === false}>{isSubmitting ? "CREATING ACCOUNT" : "CREATE ACCOUNT"}</MainButton>
    </form>
  );
}
