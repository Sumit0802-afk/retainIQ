import { useSyncExternalStore } from "react";

export interface PersistentStore<T> {
  get: () => T;
  set: (next: T | ((current: T) => T)) => void;
  subscribe: (listener: () => void) => () => void;
  initial: T;
}

/** A small localStorage-backed store. Falls back to memory when storage is unavailable. */
export function createPersistentStore<T>(key: string, initial: T): PersistentStore<T> {
  const storageKey = `retainiq:${key}`;
  const listeners = new Set<() => void>();
  let value = initial;
  let loaded = false;

  function get() {
    if (!loaded && typeof window !== "undefined") {
      loaded = true;
      try {
        const saved = window.localStorage.getItem(storageKey);
        if (saved) value = JSON.parse(saved) as T;
      } catch {
        value = initial;
      }
    }
    return value;
  }

  return {
    get,
    initial,
    set(next) {
      value = typeof next === "function" ? (next as (current: T) => T)(get()) : next;
      try {
        window.localStorage.setItem(storageKey, JSON.stringify(value));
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
