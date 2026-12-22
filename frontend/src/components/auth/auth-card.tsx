"use client";

import "./login.css";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Moon, Sun } from "lucide-react";
import { LogoMark } from "@/components/sidebar/logo";
import { useStore } from "@/lib/persistent-store";
import { themeStore } from "@/lib/stores";
import { LoginForm } from "./login-form";
import { PasswordReset } from "./password-reset";
import { SignupForm } from "./signup-form";

/** The same setting as the switch in the app's header. */
function ThemeSwitch() {
  const light = useStore(themeStore) === "light";
  return (
    <button type="button" aria-label={light ? "Use dark theme" : "Use light theme"} onClick={() => themeStore.set(light ? "slate" : "light")} className="login-round login-theme">
      {light ? <Moon className="size-4" aria-hidden /> : <Sun className="size-4" aria-hidden />}
    </button>
  );
}

function Hero({ side, active, title, text, href, action }: { side: "left" | "right"; active: boolean; title: string; text: string; href: string; action: string }) {
  return (
    <section className="login-hero" data-side={side} data-active={active} inert={!active}>
      <LogoMark className="login-watermark" />
      <h2 className="text-3xl font-bold tracking-[-0.02em]">{title}</h2>
      <p className="max-w-64 text-[var(--soft-ink)]">{text}</p>
      <Link href={href} className="login-soft login-switch">{action}</Link>
      <p className="login-status">System Protected</p>
    </section>
  );
}

/**
 * Sign in on the left, create account on the right, and a raised panel that slides over the one not in use.
 * Both forms stay on the page while it moves, so the hidden one is inert.
 */
export function AuthCard() {
  const pathname = usePathname();
  const signup = pathname === "/signup";
  const resetting = pathname === "/forgot-password" || pathname === "/reset-password";
  return (
    <main className="login">
      <ThemeSwitch />
      <div className="login-card">
        <span className="login-slider" data-side={signup ? "left" : "right"} aria-hidden />
        <section className="login-panel" data-side="left" data-active={!signup} inert={signup}>
          <div className="login-brand"><LogoMark className="size-7" />RetainIQ</div>
          {resetting ? <PasswordReset key="reset" /> : <LoginForm key="login" />}
        </section>
        <section className="login-panel" data-side="right" data-active={signup} inert={!signup}>
          <div className="login-brand"><LogoMark className="size-7" />RetainIQ</div>
          <SignupForm />
        </section>
        <Hero side="right" active={!signup} title="New here?" text="Create an account and get your own private workspace." href="/signup" action="Create account" />
        <Hero side="left" active={signup} title="Welcome back" text="Already have an account? Sign in to your workspace." href="/login" action="Sign in" />
      </div>
    </main>
  );
}
