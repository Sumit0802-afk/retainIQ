import type { Account, OrganizationSettings, ProfileSettings } from "@/types";
import { createPersistentStore } from "@/lib/persistent-store";
import { getSession, setSession } from "@/lib/session";
import { ApiError, request } from "./client";

/** Sample mode has no login. Its one account is kept in this browser. */
const sample = createPersistentStore<Account>("account", {
  user: { id: 0, name: "Sumit Bhamu", email: "sumit@retainiq.example", role: "admin", phone: "" },
  organization: { id: 0, name: "RetainIQ Demo Workspace", website: "https://retainiq.example", industry: "Software", size: "11 to 50", timezone: "Asia/Kolkata" },
  hasData: true,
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
  } catch (error) {
    // A signed-in user keeps their page during a short outage. Each card shows its own error.
    if (error instanceof ApiError && error.status === 401) setSession({ status: "signed-out" });
    else if (getSession().status !== "signed-in") setSession({ status: "unreachable" });
  }
}

export async function login(email: string, password: string) {
  signIn(await request<Account>({ path: "/auth/login", method: "POST", body: { email, password }, mock: sample.get }));
}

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
