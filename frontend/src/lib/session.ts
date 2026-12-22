import { useSyncExternalStore } from "react";
import { setStorageOwner } from "@/lib/persistent-store";
import type { Account } from "@/types";

export type Session =
  | { status: "loading" }
  | { status: "unreachable" }
  | { status: "signed-out" }
  | { status: "signed-in"; account: Account };

/** Pages for people who are not signed in. */
export const AUTH_PATHS = ["/login", "/signup", "/forgot-password", "/reset-password"];

const LOADING: Session = { status: "loading" };
const listeners = new Set<() => void>();
let session: Session = LOADING;

/** Who is signed in, for the whole website. The login itself is a cookie that JavaScript can't read. */
export function setSession(next: Session) {
  // Signing out must also hide the last user's chats and scenarios.
  if (next.status === "signed-in") setStorageOwner(next.account.user.id);
  if (next.status === "signed-out") setStorageOwner(null);
  session = next;
  listeners.forEach((listener) => listener());
}

export const getSession = () => session;

export function useSession() {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    getSession,
    () => LOADING,
  );
}

/** The signed-in user and their company. Only for components inside the app shell, which waits for the login. */
export function useAccount(): Account {
  const current = useSession();
  if (current.status !== "signed-in") throw new Error("useAccount must be used while signed in.");
  return current.account;
}

/** Where to go after signing in. Only pages of this website are allowed, never another address. */
export function safeNextPath(next: string | null) {
  return next && /^\/(?![/\\])/.test(next) && !AUTH_PATHS.some((path) => next.startsWith(path)) ? next : "/dashboard";
}
