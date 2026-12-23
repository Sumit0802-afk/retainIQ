import { useSyncExternalStore } from "react";

/** Remembers a sign-in that leaves the website for Google or GitHub and comes back. */
const AWAY_KEY = "retainiq:signing-in";
const listeners = new Set<() => void>();
let showing = false;

function setShowing(next: boolean) {
  showing = next;
  listeners.forEach((listener) => listener());
}

function setAway(away: boolean) {
  try {
    if (away) window.sessionStorage.setItem(AWAY_KEY, "1");
    else window.sessionStorage.removeItem(AWAY_KEY);
  } catch {
    // Storage can be blocked. The person then goes straight to their page.
  }
}

function isAway() {
  try {
    return window.sessionStorage.getItem(AWAY_KEY) !== null;
  } catch {
    return false;
  }
}

/** Call right after someone signs in, never when an open login is only checked again. */
export function startWelcome() {
  setAway(false);
  setShowing(true);
}

export const endWelcome = () => setShowing(false);

/** Call before leaving for Google or GitHub, then finishAway once the API has said who is signed in. */
export const startAway = () => setAway(true);

export function finishAway(signedIn: boolean) {
  if (!isAway()) return;
  if (signedIn) startWelcome();
  else setAway(false);
}

export function useIsWelcoming() {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => showing,
    () => false,
  );
}
