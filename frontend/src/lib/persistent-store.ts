import { useSyncExternalStore } from "react";

export interface PersistentStore<T> {
  get: () => T;
  set: (next: T | ((current: T) => T)) => void;
  subscribe: (listener: () => void) => () => void;
  initial: T;
}

interface StoreOptions {
  /** Keeps a separate copy for each signed-in user, so people who share a browser don't see each other's data. */
  perUser?: boolean;
}

let owner: string | null = null;
const reloadPerUserStores = new Set<() => void>();

/** Switches every per-user store to this user's copy. */
export function setStorageOwner(userId: number | null) {
  const next = userId === null ? null : `user-${userId}`;
  if (next === owner) return;
  owner = next;
  reloadPerUserStores.forEach((reload) => reload());
}

/** A small localStorage-backed store. Falls back to memory when storage is unavailable. */
export function createPersistentStore<T>(key: string, initial: T, { perUser = false }: StoreOptions = {}): PersistentStore<T> {
  const storageKey = () => (perUser && owner ? `retainiq:${owner}:${key}` : `retainiq:${key}`);
  const listeners = new Set<() => void>();
  let value = initial;
  let loaded = false;

  function get() {
    if (!loaded && typeof window !== "undefined") {
      loaded = true;
      try {
        const saved = window.localStorage.getItem(storageKey());
        if (saved) value = JSON.parse(saved) as T;
      } catch {
        value = initial;
      }
    }
    return value;
  }

  if (perUser) {
    reloadPerUserStores.add(() => {
      value = initial;
      loaded = false;
      listeners.forEach((listener) => listener());
    });
  }

  return {
    get,
    initial,
    set(next) {
      value = typeof next === "function" ? (next as (current: T) => T)(get()) : next;
      try {
        window.localStorage.setItem(storageKey(), JSON.stringify(value));
      } catch {
        // Storage can be full or blocked. The in-memory value still applies.
      }
      listeners.forEach((listener) => listener());
    },
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };
}

export function useStore<T>(store: PersistentStore<T>): T {
  return useSyncExternalStore(store.subscribe, store.get, () => store.initial);
}
