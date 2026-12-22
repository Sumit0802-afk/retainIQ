"use client";

import { useId, type ReactNode } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { Check } from "lucide-react";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Field, Input } from "@/components/ui/form";
import { Select } from "@/components/ui/select";
import { SliderField } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import { TabList, TabPanel, Tabs } from "@/components/ui/tabs";
import { SecurityForms } from "@/components/settings/security-forms";
import { useStore } from "@/lib/persistent-store";
import { useAccount } from "@/lib/session";
import { notificationSettingsStore, themeStore, type Theme } from "@/lib/stores";
import { cn } from "@/lib/utils";
import { updateOrganization, updateProfile } from "@/services/account";
import { isMock } from "@/services/client";
import type { NotificationSettings, OrganizationSettings, ProfileSettings, UserRole } from "@/types";

const ALL_TABS = [{ value: "profile", label: "Profile" }, { value: "security", label: "Security" }, { value: "organization", label: "Organization" }, { value: "notifications", label: "Notifications" }, { value: "appearance", label: "Appearance" }] as const;
/** Sample mode has no accounts, so it has nothing to secure. */
const TABS = ALL_TABS.filter((tab) => !isMock || tab.value !== "security");
type Tab = (typeof ALL_TABS)[number]["value"];

const profileSchema = z.object({
  name: z.string().trim().min(2, "Enter your name.").max(60, "Keep your name under 60 characters."),
  phone: z.string().trim().regex(/^$|^\+?[\d\s-]{8,16}$/, "Enter 8 to 16 digits, or leave this empty."),
});

const organizationSchema = z.object({
  name: z.string().trim().min(2, "Enter your organization's name.").max(80, "Keep the name under 80 characters."),
  website: z.union([z.literal(""), z.url({ protocol: /^https?$/ })], { error: "Enter a full address, like https://company.com, or leave this empty." }),
  industry: z.string(),
  size: z.string(),
  timezone: z.string(),
});

const toOptions = (values: string[]) => values.map((value) => ({ value, label: value }));
const INDUSTRIES = toOptions(["Software", "Financial services", "Education", "Healthcare", "Retail", "Other"]);
const SIZES = toOptions(["1 to 10", "11 to 50", "51 to 200", "201 to 1,000", "Over 1,000"]);
const TIMEZONES = [{ value: "Asia/Kolkata", label: "India (GMT+5:30)" }, { value: "Asia/Singapore", label: "Singapore (GMT+8)" }, { value: "Asia/Dubai", label: "Dubai (GMT+4)" }, { value: "Europe/London", label: "London" }, { value: "America/New_York", label: "New York" }];

const ROLES: Record<UserRole, string> = { admin: "Admin", member: "Member", viewer: "Viewer" };

async function save(action: Promise<void>, done: string) {
  try {
    await action;
    toast.success(done);
  } catch (error) {
    toast.error(error instanceof Error ? error.message : "Your changes weren't saved. Try again.");
  }
}

function SaveBar({ dirty, saving, onDiscard }: { dirty: boolean; saving: boolean; onDiscard: () => void }) {
  return (
    <div className="flex items-center justify-end gap-2 border-t px-5 py-3">
      {dirty && <Button variant="ghost" onClick={onDiscard}>Discard changes</Button>}
      <Button type="submit" disabled={!dirty || saving}>Save changes</Button>
    </div>
  );
}

function ProfileForm() {
  const { user } = useAccount();
  const { register, handleSubmit, reset, formState: { errors, isDirty, isSubmitting } } = useForm<ProfileSettings>({ resolver: zodResolver(profileSchema), values: { name: user.name, phone: user.phone } });
  return (
    <Card>
      <form noValidate onSubmit={handleSubmit((v) => save(updateProfile(v), "Profile saved."))}>
        <CardHeader title="Your profile" description="Your name appears in the sidebar and on campaigns you create." />
        <div className="grid gap-4 p-5 sm:grid-cols-2">
          <Field label="Full name" error={errors.name?.message}><Input autoComplete="name" {...register("name")} /></Field>
          <Field label="Role"><Input value={ROLES[user.role]} readOnly disabled className="opacity-70" /></Field>
          <Field label="Email" hint="You sign in with this email."><Input value={user.email} readOnly disabled className="opacity-70" /></Field>
          <Field label="Phone (optional)" error={errors.phone?.message}><Input type="tel" autoComplete="tel" {...register("phone")} /></Field>
        </div>
        <SaveBar dirty={isDirty} saving={isSubmitting} onDiscard={() => reset()} />
      </form>
    </Card>
  );
}

function OrganizationForm() {
  const { organization, user } = useAccount();
  const readOnly = user.role !== "admin";
  const { name, website, industry, size, timezone } = organization;
  const { control, register, handleSubmit, reset, formState: { errors, isDirty, isSubmitting } } = useForm<OrganizationSettings>({ resolver: zodResolver(organizationSchema), values: { name, website, industry, size, timezone } });
  const choice = (name: "industry" | "size" | "timezone", label: string, options: { value: string; label: string }[]) => (
    <Controller control={control} name={name} render={({ field }) => <Field label={label}><Select value={field.value} onValueChange={field.onChange} options={options} className="w-full" /></Field>} />
  );
  return (
    <Card>
      <form noValidate onSubmit={handleSubmit((v) => save(updateOrganization(v), "Organization saved."))}>
        <CardHeader title="Organization" description={readOnly ? "Only an admin can change these details." : "Details shared by everyone in your workspace."} />
        <fieldset disabled={readOnly} className={cn("grid gap-4 p-5 sm:grid-cols-2", readOnly && "opacity-70")}>
          <Field label="Name" error={errors.name?.message}><Input autoComplete="organization" {...register("name")} /></Field>
          <Field label="Website" error={errors.website?.message}><Input type="url" autoComplete="url" {...register("website")} /></Field>
          {choice("industry", "Industry", INDUSTRIES)}
          {choice("size", "Company size", SIZES)}
          {choice("timezone", "Time zone", TIMEZONES)}
        </fieldset>
        {!readOnly && <SaveBar dirty={isDirty} saving={isSubmitting} onDiscard={() => reset()} />}
      </form>
    </Card>
  );
}

function SwitchRow({ label, description, checked, onChange, children }: { label: string; description: string; checked: boolean; onChange: (on: boolean) => void; children?: ReactNode }) {
  const id = useId();
  return (
    <div className="border-b px-5 py-4 last:border-0">
      <div className="flex items-center justify-between gap-6">
        <div><label htmlFor={id} className="font-medium">{label}</label><p id={`${id}-d`} className="text-sm text-subtle">{description}</p></div>
        <Switch id={id} aria-describedby={`${id}-d`} checked={checked} onCheckedChange={onChange} />
      </div>
      {children}
    </div>
  );
}

function NotificationsForm() {
  const settings = useStore(notificationSettingsStore);
  const set = <K extends keyof NotificationSettings>(key: K, value: NotificationSettings[K]) => notificationSettingsStore.set((s) => ({ ...s, [key]: value }));
  return (
    <Card>
      <CardHeader title="Notifications" description="Changes save as you make them. Delivery starts once the backend is connected." className="pb-2" />
      <SwitchRow label="Leaving risk alerts" description="When a customer crosses your risk threshold" checked={settings.riskAlerts} onChange={(v) => set("riskAlerts", v)}>
        {settings.riskAlerts && <div className="mt-3 max-w-sm"><SliderField label="Risk threshold" value={settings.riskThreshold} min={20} max={90} step={5} format={(v) => `${v}%`} onValueChange={(v) => set("riskThreshold", v)} /></div>}
      </SwitchRow>
      <SwitchRow label="Campaign updates" description="When a campaign starts, ends or gets its first results" checked={settings.campaignUpdates} onChange={(v) => set("campaignUpdates", v)} />
      <SwitchRow label="Weekly summary" description="Leaving risk, revenue and at-risk customers, every Monday" checked={settings.weeklySummary} onChange={(v) => set("weeklySummary", v)} />
      <SwitchRow label="Model alerts" description="When a training run fails or a model needs review" checked={settings.modelAlerts} onChange={(v) => set("modelAlerts", v)} />
    </Card>
  );
}

const THEMES: { value: Theme; label: string; description: string }[] = [
  { value: "slate", label: "Slate", description: "The RetainIQ default" },
  { value: "midnight", label: "Midnight", description: "Darker, for low light" },
  { value: "light", label: "Light", description: "For bright rooms and print" },
];

function ThemePreview({ theme }: { theme: Theme }) {
  return (
    <span data-theme={theme} aria-hidden className="flex h-24 overflow-hidden rounded-lg border bg-background">
      <span className="w-1/4 border-r bg-sidebar p-2"><span className="block h-1.5 rounded-full bg-primary" /><span className="mt-1.5 block h-1.5 rounded-full bg-raised" /><span className="mt-1.5 block h-1.5 rounded-full bg-raised" /></span>
      <span className="grid flex-1 grid-cols-2 gap-1.5 p-2"><span className="rounded border bg-card" /><span className="rounded border bg-card" /><span className="col-span-2 flex items-end gap-1 rounded border bg-card px-2 pt-2">{[40, 55, 50, 70, 85].map((h) => <span key={h} className="flex-1 rounded-t-xs bg-chart-1" style={{ height: `${h}%` }} />)}</span></span>
    </span>
  );
}

function AppearanceForm() {
  const theme = useStore(themeStore);
  return (
    <Card>
      <CardHeader title="Theme" description="Applies to this browser." />
      <div role="radiogroup" aria-label="Theme" className="grid gap-4 p-5 sm:grid-cols-3">
        {THEMES.map((t) => (
          <label key={t.value} className={cn("cursor-pointer rounded-xl border p-2.5 transition-colors hover:border-border-strong has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-primary-text", theme === t.value && "border-primary hover:border-primary")}>
            <input type="radio" name="theme" value={t.value} checked={theme === t.value} onChange={() => themeStore.set(t.value)} className="sr-only" />
            <ThemePreview theme={t.value} />
            <span className="mt-2.5 flex items-center justify-between px-1"><span><span className="block font-medium">{t.label}</span><span className="block text-sm text-subtle">{t.description}</span></span>{theme === t.value && <Check className="size-4 text-primary-text" aria-hidden />}</span>
          </label>
        ))}
      </div>
    </Card>
  );
}

const PANELS: Record<Tab, () => ReactNode> = { profile: ProfileForm, security: SecurityForms, organization: OrganizationForm, notifications: NotificationsForm, appearance: AppearanceForm };

export function SettingsView() {
  const params = useSearchParams();
  const pathname = usePathname();
  const tab = TABS.find((t) => t.value === params.get("tab"))?.value ?? "profile";
  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader title="Settings" />
      <Tabs value={tab} onValueChange={(v) => window.history.replaceState(null, "", `${pathname}?tab=${v}`)}>
        <TabList items={TABS} label="Settings" className="mb-5" />
        {TABS.map(({ value }) => { const Panel = PANELS[value]; return <TabPanel key={value} value={value}><Panel /></TabPanel>; })}
      </Tabs>
    </div>
  );
}
