"use client";

import "./login.css";
import { useId, useState, type ReactNode } from "react";
import Image from "next/image";
import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeft, Eye, EyeOff, LockKeyhole, Mail, Moon, ShieldCheck, Sun } from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { ShyButton } from "@/components/auth/shy-button";
import { LogoMark } from "@/components/sidebar/logo";
import { useStore } from "@/lib/persistent-store";
import { themeStore } from "@/lib/stores";
import { login } from "@/services/account";

const schema = z.object({
  email: z.string().trim().pipe(z.email("Enter a valid email address, like name@company.com.")),
  password: z.string().min(1, "Enter your password."),
});

type LoginValues = z.infer<typeof schema>;

function LockScene() {
  return (
    <section aria-label="Secure access" className="login-scene">
      <p className="flex items-center gap-2 self-start text-lg font-bold"><LogoMark className="size-8" />RetainIQ</p>
      <div className="login-stage" aria-hidden>
        <span className="login-ring login-ring-outer" />
        <span className="login-ring login-ring-inner" />
        <span className="login-halo" />
        <span className="login-shadow" />
        <div className="login-lock">
          <Image src="/login-lock.webp" alt="" width={666} height={917} sizes="(max-width: 44rem) 8rem, 14rem" priority />
          <span className="login-glow" />
        </div>
      </div>
      <div className="flex flex-col items-center gap-3">
        <p className="text-sm font-bold tracking-[0.32em]">SECURE ACCESS</p>
        <p className="login-status">System Protected</p>
      </div>
    </section>
  );
}

/** The same setting as the switch in the app's header. */
function ThemeSwitch() {
  const light = useStore(themeStore) === "light";
  return (
    <button type="button" aria-label={light ? "Use dark theme" : "Use light theme"} onClick={() => themeStore.set(light ? "slate" : "light")} className="login-round login-theme">
      {light ? <Moon className="size-4" aria-hidden /> : <Sun className="size-4" aria-hidden />}
    </button>
  );
}

function LoginField({ label, error, icon, children }: { label: string; error?: string; icon: ReactNode; children: (field: { id: string; "aria-invalid"?: boolean; "aria-describedby"?: string }) => ReactNode }) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="mb-2 block text-sm font-semibold">{label}</label>
      <div className="login-field" data-invalid={Boolean(error)}>
        {icon}
        {children({ id, "aria-invalid": error ? true : undefined, "aria-describedby": error ? `${id}-error` : undefined })}
      </div>
      {error && <p id={`${id}-error`} className="mt-2 text-sm text-critical">{error}</p>}
    </div>
  );
}

/** No reset emails exist yet, so this says who can help instead of pretending to send one. */
function ForgotPassword({ email, onBack }: { email: string; onBack: () => void }) {
  // Only a plain address is put into the command, so it is always safe to paste.
  const address = /^[\w.+-]+@[\w-]+(\.[\w-]+)+$/.test(email.trim()) ? email.trim() : "name@company.com";
  return (
    <section className="login-panel login-enter">
      <p className="text-xs font-bold tracking-[0.24em] text-[var(--link)]">PASSWORD HELP</p>
      <h1 className="mt-2 text-3xl font-bold tracking-[-0.02em]">Forgot your password?</h1>
      <p className="mt-2 text-[var(--soft-ink)]">RetainIQ can&apos;t email a reset link yet. Ask the person who set up your login to give you a new password. Your old one then stops working.</p>
      {process.env.NODE_ENV === "development" && (
        <div className="login-note mt-5">
          <p className="text-sm font-semibold">Running RetainIQ on this computer?</p>
          <p className="mt-1 text-sm text-[var(--soft-ink)]">Open PowerShell in the backend folder and run this. It asks you for a new password.</p>
          <code className="mt-2 block break-words text-sm">.\.venv\Scripts\python.exe -m scripts.create_user {address}</code>
        </div>
      )}
      <p className="mt-6"><button type="button" autoFocus onClick={onBack} className="login-link inline-flex items-center gap-2"><ArrowLeft className="size-4" aria-hidden />Back to sign in</button></p>
    </section>
  );
}

/** Only signs in. The app shell then opens the page the person wanted. */
export function LoginView() {
  const [visible, setVisible] = useState(false);
  const [forgot, setForgot] = useState(false);
  const { register, handleSubmit, setError, setFocus, resetField, getValues, formState: { errors, isSubmitting } } = useForm<LoginValues>({
    resolver: zodResolver(schema), defaultValues: { email: "", password: "" },
  });

  async function submit({ email, password }: LoginValues) {
    try {
      await login(email, password);
    } catch (error) {
      resetField("password");
      setError("root", { message: error instanceof Error ? error.message : "Signing in didn't work. Try again." });
      setFocus("password");
    }
  }

  return (
    <main className="login">
      <div className="login-card">
        <ThemeSwitch />
        <LockScene />
        {forgot ? <ForgotPassword email={getValues("email")} onBack={() => setForgot(false)} /> : (
          <section className="login-panel login-enter">
            <p className="text-xs font-bold tracking-[0.24em] text-[var(--link)]">AUTHENTICATION</p>
            <h1 className="mt-2 text-4xl font-bold tracking-[-0.02em]">Welcome Back</h1>
            <p className="mt-1.5 text-[var(--soft-ink)]">Your secure workspace is just one step away.</p>
            <form method="post" noValidate onSubmit={handleSubmit(submit)} className="mt-6 grid gap-4">
              {errors.root && <p role="alert" className="login-note py-3 text-sm font-medium text-critical">{errors.root.message}</p>}
              <LoginField label="Email" error={errors.email?.message} icon={<Mail aria-hidden />}>
                {(field) => <input type="email" autoComplete="username" placeholder="name@company.com" {...field} {...register("email")} />}
              </LoginField>
              <LoginField label="Password" error={errors.password?.message} icon={<LockKeyhole aria-hidden />}>
                {(field) => (
                  <>
                    <input type={visible ? "text" : "password"} autoComplete="current-password" maxLength={128} placeholder="Your password" {...field} {...register("password")} />
                    <button type="button" aria-label={visible ? "Hide password" : "Show password"} onClick={() => setVisible(!visible)} className="login-round">
                      {visible ? <EyeOff className="size-4" aria-hidden /> : <Eye className="size-4" aria-hidden />}
                    </button>
                  </>
                )}
              </LoginField>
              <button type="button" onClick={() => setForgot(true)} className="login-link justify-self-end text-xs tracking-[0.08em]">FORGOT PASSWORD?</button>
              <ShyButton disabled={isSubmitting}>{isSubmitting ? "SIGNING IN" : "SIGN IN"}</ShyButton>
            </form>
            <p className="mt-4 flex items-start gap-2 text-sm text-[var(--soft-ink)]"><ShieldCheck className="mt-0.5 size-4 shrink-0 text-good" aria-hidden />Five wrong passwords pause sign-in for 15 minutes.</p>
          </section>
        )}
      </div>
    </main>
  );
}
