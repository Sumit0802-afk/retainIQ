"use client";

import { useId, useState, type ReactNode } from "react";
import { encode } from "uqr";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Field, Input } from "@/components/ui/form";
import { useResource } from "@/hooks/use-resource";
import { isStrong, passwordRules } from "@/lib/password";
import { useAccount } from "@/lib/session";
import {
  changePassword, disableTwoFactor, enableTwoFactor, getActivity, getAuthOptions, getDevices, loadSession, sendPhoneCode, setUpTwoFactor, signOutDevice, signOutOthers, verifyPhone,
} from "@/services/account";
import type { LoginEvent } from "@/types";

const time = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" });
const when = (iso: string) => time.format(new Date(iso));

const METHODS: Record<string, string> = { password: "Password", email_code: "Email code", google: "Google", github: "GitHub", two_factor: "Two-step code" };
const WARNINGS: Record<NonNullable<LoginEvent["warning"]>, string> = { new_device: "New device", after_wrong_passwords: "After wrong passwords" };

/** Runs one action at a time and keeps the sentence to show when it fails. */
function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError(undefined);
    try {
      await action();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Something went wrong. Try again.");
    }
    setBusy(false);
  }
  return { busy, error, setError, run };
}

function PasswordCard() {
  const { user } = useAccount();
  const { busy, error, setError, run } = useAction();
  const [values, setValues] = useState({ current: "", password: "", confirm: "" });
  const personal = [user.username, user.email.split("@")[0]];
  const missing = passwordRules(values.password, personal).filter((rule) => !rule.met);
  const set = (key: keyof typeof values) => ({ value: values[key], onChange: (e: { target: { value: string } }) => setValues({ ...values, [key]: e.target.value }) });
  // Without a password, only an account with two-step login has something to confirm with.
  const confirmWith = user.hasPassword ? "Current password" : user.twoFactor ? "Code from your authenticator app" : null;

  function submit() {
    if (!isStrong(values.password, personal)) return setError("Choose a stronger password.");
    if (values.password !== values.confirm) return setError("The two passwords don't match.");
    void run(async () => {
      await changePassword(values.current, values.password);
      setValues({ current: "", password: "", confirm: "" });
      toast.success("Password saved. Your other devices were signed out.");
    });
  }

  return (
    <Card>
      <form noValidate onSubmit={(event) => { event.preventDefault(); submit(); }}>
        <CardHeader title={user.hasPassword ? "Change password" : "Set a password"} description="Your other devices are signed out when you save." />
        <div className="grid gap-4 p-5 sm:grid-cols-2">
          {confirmWith && <Field label={confirmWith} className="sm:col-span-2 sm:max-w-[calc(50%-0.5rem)]"><Input type={user.hasPassword ? "password" : "text"} autoComplete={user.hasPassword ? "current-password" : "one-time-code"} {...set("current")} /></Field>}
          <Field label="New password" hint={values.password ? (missing.length ? `Add ${missing.map((rule) => rule.label).join(", ")}.` : "Strong password.") : "8 or more characters, with small and capital letters, a number and a symbol."}>
            <Input type="password" autoComplete="new-password" {...set("password")} />
          </Field>
          <Field label="Confirm new password"><Input type="password" autoComplete="new-password" {...set("confirm")} /></Field>
          {error && <p role="alert" className="text-sm text-critical sm:col-span-2">{error}</p>}
        </div>
        <div className="flex justify-end border-t px-5 py-3"><Button type="submit" disabled={busy || !values.password}>Save password</Button></div>
      </form>
    </Card>
  );
}

/** Dark on white in every theme, because cameras need that. */
function QrCode({ text }: { text: string }) {
  const { data, size } = encode(text, { border: 2 });
  const path = data.flatMap((row, y) => row.map((on, x) => (on ? `M${x} ${y}h1v1h-1z` : ""))).join("");
  return <svg viewBox={`0 0 ${size} ${size}`} role="img" aria-label="QR code for your authenticator app" shapeRendering="crispEdges" className="size-44 shrink-0 rounded-lg bg-white"><path d={path} fill="#111" /></svg>;
}

function InlineForm({ label, button, danger, code, busy, onSubmit, onCancel }: { label: string; button: string; danger?: boolean; code?: boolean; busy: boolean; onSubmit: (value: string) => void; onCancel?: () => void }) {
  const [value, setValue] = useState("");
  const id = useId();
  return (
    <form className="flex flex-wrap items-end gap-2" onSubmit={(event) => { event.preventDefault(); onSubmit(value.trim()); }}>
      <div className="min-w-0 flex-1 basis-52 sm:max-w-72">
        <label htmlFor={id} className="mb-1.5 block text-sm font-medium">{label}</label>
        <Input id={id} autoFocus type={code ? "text" : "password"} inputMode={code ? "numeric" : undefined} autoComplete={code ? "one-time-code" : "current-password"} value={value} onChange={(e) => setValue(e.target.value)} />
      </div>
      <Button type="submit" variant={danger ? "danger" : "primary"} disabled={busy || !value}>{button}</Button>
      {onCancel && <Button variant="ghost" onClick={onCancel}>Cancel</Button>}
    </form>
  );
}

type TwoFactorStep = { name: "idle" | "confirm" } | { name: "scan"; secret: string; uri: string } | { name: "codes"; codes: string[] };

function TwoFactorCard() {
  const { user } = useAccount();
  const { busy, error, setError, run } = useAction();
  const [step, setStep] = useState<TwoFactorStep>({ name: "idle" });
  const cancel = () => { setError(undefined); setStep({ name: "idle" }); };
  const setUp = (password: string) => run(async () => setStep({ name: "scan", ...(await setUpTwoFactor(password)) }));

  let body: ReactNode;
  if (step.name === "codes") {
    body = (
      <>
        <p>Two-step login is on. Save these recovery codes somewhere safe. Each one works once if you lose your phone, and <strong>they won&apos;t be shown again</strong>.</p>
        <ul className="grid max-w-sm grid-cols-2 gap-x-6 gap-y-1 rounded-lg border bg-background/60 p-4 font-mono">{step.codes.map((code) => <li key={code}>{code}</li>)}</ul>
        <Button className="justify-self-start" onClick={() => void run(async () => { await loadSession(); setStep({ name: "idle" }); })}>I saved them</Button>
      </>
    );
  } else if (step.name === "scan") {
    body = (
      <div className="flex flex-wrap items-start gap-5">
        <QrCode text={step.uri} />
        <div className="grid min-w-0 flex-1 basis-64 gap-4">
          <p>Scan this with Google Authenticator, Microsoft Authenticator or a similar app. If you can&apos;t scan it, type this key into the app:</p>
          <p className="break-all font-mono text-sm">{step.secret}</p>
          <InlineForm label="Six-digit code from the app" button="Turn on" code busy={busy} onSubmit={(code) => void run(async () => setStep({ name: "codes", codes: await enableTwoFactor(code) }))} onCancel={cancel} />
        </div>
      </div>
    );
  } else if (step.name === "confirm") {
    body = user.twoFactor
      ? <InlineForm label={user.hasPassword ? "Your password" : "Code from your app"} code={!user.hasPassword} button="Turn off" danger busy={busy} onSubmit={(password) => void run(async () => { await disableTwoFactor(password); setStep({ name: "idle" }); })} onCancel={cancel} />
      : <InlineForm label="Your password" button="Continue" busy={busy} onSubmit={(password) => void setUp(password)} onCancel={cancel} />;
  } else {
    const start = () => (user.twoFactor || user.hasPassword ? setStep({ name: "confirm" }) : void setUp(""));
    body = <Button variant={user.twoFactor ? "danger" : "primary"} disabled={busy} className="justify-self-start" onClick={start}>{user.twoFactor ? "Turn off two-step login" : "Turn on two-step login"}</Button>;
  }

  return (
    <Card>
      <CardHeader title="Two-step login" description="Asks for a code from an app on your phone after your password." action={<Badge tone={user.twoFactor ? "good" : "neutral"}>{user.twoFactor ? "On" : "Off"}</Badge>} />
      <div className="grid gap-4 p-5">{body}{error && <p role="alert" className="text-sm text-critical">{error}</p>}</div>
    </Card>
  );
}

function PhoneCard() {
  const { user } = useAccount();
  const options = useResource(getAuthOptions, undefined).data;
  const { busy, error, run } = useAction();
  const [sent, setSent] = useState(false);
  if (!options?.sms || !user.phone) return null;
  return (
    <Card>
      <CardHeader title="Mobile number" description={user.phone} action={<Badge tone={user.phoneVerified ? "good" : "warning"}>{user.phoneVerified ? "Confirmed" : "Not confirmed"}</Badge>} />
      <div className="grid gap-4 p-5">
        {!user.phoneVerified && (sent
          ? <InlineForm label="Code from the text message" button="Confirm" code busy={busy} onSubmit={(code) => void run(async () => { await verifyPhone(code); setSent(false); })} onCancel={() => setSent(false)} />
          : <Button className="justify-self-start" disabled={busy} onClick={() => void run(async () => { await sendPhoneCode(); setSent(true); })}>Text me a code</Button>)}
        {error && <p role="alert" className="text-sm text-critical">{error}</p>}
      </div>
    </Card>
  );
}

function ListState({ loading, error, empty }: { loading: boolean; error?: Error; empty: boolean }) {
  if (error) return <p role="alert" className="px-5 pb-5 pt-3 text-sm text-critical">{error.message}</p>;
  return loading || empty ? <p className="px-5 pb-5 pt-3 text-sm text-subtle">{loading ? "Loading" : "Nothing here yet."}</p> : null;
}

function DevicesCard() {
  const devices = useResource(getDevices, undefined);
  const { busy, error, run } = useAction();
  const end = (action: () => Promise<void>) => void run(async () => { await action(); devices.refresh(); });
  return (
    <Card>
      <CardHeader title="Your devices" description="Where your account is signed in now." action={(devices.data?.length ?? 0) > 1 && <Button size="sm" variant="danger" disabled={busy} onClick={() => end(signOutOthers)}>Sign out other devices</Button>} />
      <ListState loading={devices.loading} error={devices.error} empty={false} />
      {error && <p role="alert" className="px-5 pt-3 text-sm text-critical">{error}</p>}
      <ul className="mt-2">
        {devices.data?.map((d) => (
          <li key={d.id} className="flex flex-wrap items-center justify-between gap-3 border-t px-5 py-3 first:border-0">
            <div><p className="font-medium">{d.device}</p><p className="text-sm text-subtle">{d.ipAddress ? `${d.ipAddress}, ` : ""}last used {when(d.lastSeenAt)}</p></div>
            {d.current ? <Badge tone="good">This device</Badge> : <Button size="sm" variant="outline" disabled={busy} aria-label={`Sign out ${d.device}`} onClick={() => end(() => signOutDevice(d.id))}>Sign out</Button>}
          </li>
        ))}
      </ul>
    </Card>
  );
}

function ActivityCard() {
  const activity = useResource(getActivity, undefined);
  return (
    <Card>
      <CardHeader title="Sign-in history" description="The last 20 times someone signed in or tried to." />
      <ListState loading={activity.loading} error={activity.error} empty={activity.data?.length === 0} />
      <ul className="mt-2">
        {activity.data?.map((e) => (
          <li key={e.id} className="flex flex-wrap items-center justify-between gap-3 border-t px-5 py-3 first:border-0">
            <div><p className="font-medium">{e.device}</p><p className="text-sm text-subtle">{METHODS[e.method] ?? e.method}{e.ipAddress ? `, ${e.ipAddress}` : ""}, {when(e.createdAt)}</p></div>
            <div className="flex gap-2">{e.warning && <Badge tone="warning">{WARNINGS[e.warning]}</Badge>}<Badge tone={e.succeeded ? "good" : "critical"}>{e.succeeded ? "Signed in" : "Failed"}</Badge></div>
          </li>
        ))}
      </ul>
    </Card>
  );
}

export function SecurityForms() {
  return <div className="grid gap-5"><PasswordCard /><TwoFactorCard /><PhoneCard /><DevicesCard /><ActivityCard /></div>;
}
