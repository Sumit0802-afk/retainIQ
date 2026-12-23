import type { Account, AuthOptions, CodeSent, DeviceSession, LoginEvent, LoginResult, OrganizationSettings, ProfileSettings, SignupInput } from "@/types";
import { createPersistentStore } from "@/lib/persistent-store";
import { getSession, setSession } from "@/lib/session";
import { finishAway, startWelcome } from "@/lib/welcome";
import { ApiError, request } from "./client";

/** Sample mode has no login. Its one account is kept in this browser. */
const sample = createPersistentStore<Account>("account", {
  user: { id: 0, name: "Sumit Bhamu", email: "sumit@retainiq.example", role: "admin", phone: "", username: "", phoneVerified: false, twoFactor: false, hasPassword: true },
  organization: { id: 0, name: "RetainIQ Demo Workspace", website: "https://retainiq.example", industry: "Software", size: "11 to 50", timezone: "Asia/Kolkata" },
  hasData: true,
  lastLogin: null,
});

function saveSample(change: (account: Account) => Account) {
  sample.set(change);
  return sample.get();
}

const signIn = (account: Account) => setSession({ status: "signed-in", account });

/** Asks the API who is signed in. */
export async function loadSession() {
  try {
    signIn(await request<Account>({ path: "/auth/me", mock: sample.get, delay: 0 }));
    finishAway(true);
  } catch (error) {
    // A signed-in user keeps their page during a short outage. Each card shows its own error.
    if (error instanceof ApiError && error.status === 401) {
      finishAway(false);
      setSession({ status: "signed-out" });
    }
    else if (getSession().status !== "signed-in") setSession({ status: "unreachable" });
  }
}

/** Sample mode has no accounts, so nothing below is ever called there. */
const noSample = (): never => {
  throw new Error("Accounts need the API. Set NEXT_PUBLIC_DATA_SOURCE to api.");
};

const post = <T>(path: string, body?: unknown) => request<T>({ path: `/auth/${path}`, method: "POST", body, mock: noSample });

export const getAuthOptions = () => request<AuthOptions>({ path: "/auth/options", mock: () => ({ google: false, github: false, sms: false, email: "off" as const }) });

/** Signs in when nothing else is needed. Otherwise the result says which step is next. */
async function finish(result: LoginResult) {
  if (result.account) {
    startWelcome();
    signIn(result.account);
  }
  return result;
}

export const login = async (identifier: string, password: string, remember: boolean) => finish(await post<LoginResult>("login", { identifier, password, remember }));
export const loginWithTwoFactor = async (code: string) => finish(await post<LoginResult>("login/two-factor", { code }));
export const sendLoginCode = (email: string) => post<CodeSent>("login/code", { email });
export const loginWithCode = async (email: string, code: string, remember: boolean) => finish(await post<LoginResult>("login/code/check", { email, code, remember }));

export const isUsernameFree = async (username: string) =>
  (await request<{ available: boolean }>({ path: `/auth/username?username=${encodeURIComponent(username)}`, mock: noSample })).available;
export const signUp = (input: SignupInput) => post<CodeSent>("signup", { ...input, acceptTerms: true, acceptPrivacy: true });
export const changeSignupContact = (token: string, email: string) => post<CodeSent>("signup/contact", { token, email });
export const verifyEmail = (email: string, code: string) => post<void>("verify-email", { email, code });
export const resendVerification = (email: string) => post<CodeSent>("verify-email/resend", { email });

export const forgotPassword = (email: string) => post<CodeSent>("password/forgot", { email });
export const checkReset = async (proof: { token: string } | { email: string; code: string }) => (await post<{ token: string }>("password/check", proof)).token;
export const resetPassword = (token: string, password: string) => post<void>("password/reset", { token, password });

export const changePassword = async (current: string, password: string) => {
  await post<void>("password", { current, password });
  await loadSession();
};
export const getDevices = () => request<DeviceSession[]>({ path: "/auth/sessions", mock: () => [] });
export const signOutDevice = (id: number) => request<void>({ path: `/auth/sessions/${id}`, method: "DELETE", mock: noSample });
export const signOutOthers = () => post<void>("sessions/end-others");
export const getActivity = () => request<LoginEvent[]>({ path: "/auth/activity", mock: () => [] });
export const setUpTwoFactor = (password: string) => post<{ secret: string; uri: string }>("two-factor/setup", { password });
export const enableTwoFactor = async (code: string) => (await post<{ codes: string[] }>("two-factor/enable", { code })).codes;
export const disableTwoFactor = async (password: string) => {
  await post<void>("two-factor/disable", { password });
  await loadSession();
};
export const sendPhoneCode = () => post<void>("phone/code");
export const verifyPhone = async (code: string) => signIn(await post<Account>("phone/verify", { code }));

export async function logout() {
  await request<void>({ path: "/auth/logout", method: "POST", mock: () => undefined });
  setSession({ status: "signed-out" });
}

export async function updateProfile({ name, phone }: ProfileSettings) {
  signIn(await request<Account>({
    path: "/auth/me", method: "PATCH", body: { name, phone },
    mock: () => saveSample((a) => ({ ...a, user: { ...a.user, name, phone } })),
  }));
}

export async function updateOrganization(organization: OrganizationSettings) {
  signIn(await request<Account>({
    path: "/auth/organization", method: "PATCH", body: organization,
    mock: () => saveSample((a) => ({ ...a, organization: { ...a.organization, ...organization } })),
  }));
}
