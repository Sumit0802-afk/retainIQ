"use client";

import { useCallback, useEffect, useState } from "react";

interface State<T> {
  key: string;
  data?: T;
  error?: Error;
}

export interface Resource<T> {
  data: T | undefined;
  error: Error | undefined;
  /** True until the first result arrives. */
  loading: boolean;
  /** True while newer data is on its way and older data is still shown. */
  refreshing: boolean;
  refresh: () => void;
}

/**
 * Loads data from a service function. `service` must be a stable reference and
 * `arg` must be serialisable, because a change in either one reloads the data.
 */
export function useResource<A, T>(service: (arg: A) => Promise<T>, arg: A): Resource<T> {
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<State<T>>({ key: "" });
  const argKey = JSON.stringify(arg) ?? "";
  const key = `${attempt}:${argKey}`;

  useEffect(() => {
    let current = true;
    service((argKey ? JSON.parse(argKey) : undefined) as A).then(
      (data) => current && setState({ key, data }),
      (reason: unknown) =>
        current && setState({ key, error: reason instanceof Error ? reason : new Error("The request failed.") }),
    );
    return () => {
      current = false;
    };
  }, [service, argKey, key]);

  const settled = state.key === key;
  return {
    data: state.data,
    error: settled ? state.error : undefined,
    loading: !settled && state.data === undefined,
    refreshing: !settled && state.data !== undefined,
    refresh: useCallback(() => setAttempt((n) => n + 1), []),
  };
}
