"use client";

import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { Eye, EyeOff } from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { LogoMark } from "@/components/sidebar/logo";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/form";
import { login } from "@/services/account";

const schema = z.object({
  email: z.string().trim().pipe(z.email("Enter a valid email address, like name@company.com.")),
  password: z.string().min(1, "Enter your password."),
});

type LoginValues = z.infer<typeof schema>;

/** Only signs in. The app shell then opens the page the person wanted. */
export function LoginView() {
  const [visible, setVisible] = useState(false);
  const { register, handleSubmit, setError, setFocus, resetField, formState: { errors, isSubmitting } } = useForm<LoginValues>({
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
    <main className="flex min-h-dvh flex-col items-center justify-center px-4 py-10">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex flex-col items-center text-center">
          <LogoMark className="size-14" />
          <h1 className="mt-4 text-2xl font-bold tracking-[-0.01em]">Sign in to RetainIQ</h1>
          <p className="mt-1 text-muted-foreground">See which customers may leave, and why.</p>
        </div>
        <form method="post" noValidate onSubmit={handleSubmit(submit)} className="grid gap-4 rounded-xl border bg-card p-6">
          {errors.root && <p role="alert" className="rounded-lg border border-critical/40 bg-critical/10 px-3 py-2 text-sm text-critical">{errors.root.message}</p>}
          <Field label="Email" error={errors.email?.message}>
            <Input type="email" autoComplete="username" autoFocus className="h-10" {...register("email")} />
          </Field>
          <div className="relative">
            <Field label="Password" error={errors.password?.message}>
              <Input type={visible ? "text" : "password"} autoComplete="current-password" maxLength={128} className="h-10 pr-11" {...register("password")} />
            </Field>
            <button type="button" aria-label={visible ? "Hide password" : "Show password"} onClick={() => setVisible(!visible)} className="absolute right-1 top-[1.8125rem] flex size-8 items-center justify-center rounded-md text-subtle transition-colors hover:text-foreground">
              {visible ? <EyeOff className="size-4" aria-hidden /> : <Eye className="size-4" aria-hidden />}
            </button>
          </div>
          <Button type="submit" disabled={isSubmitting} className="mt-1 h-10 w-full">{isSubmitting ? "Signing in" : "Sign in"}</Button>
        </form>
        <p className="mt-5 text-center text-sm text-subtle">You only see your own company&apos;s customers.</p>
      </div>
    </main>
  );
}
