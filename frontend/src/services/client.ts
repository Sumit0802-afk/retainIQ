const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

/** Sample data is the default until the FastAPI endpoints exist. */
export const isMock = process.env.NEXT_PUBLIC_DATA_SOURCE !== "api";

interface RequestOptions<T> {
  path: string;
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  /** Sample response, used when NEXT_PUBLIC_DATA_SOURCE is "mock". */
  mock: () => T;
  /** Simulated delay in milliseconds. */
  delay?: number;
  /** Return null instead of an error when the API says the item doesn't exist. */
  nullIfMissing?: boolean;
}

/** The only place that decides between sample data and the real API. */
export async function request<T>({ path, method = "GET", body, mock, delay = 180, nullIfMissing = false }: RequestOptions<T>): Promise<T> {
  if (isMock) {
    await new Promise((resolve) => setTimeout(resolve, delay));
    return mock();
  }
  const response = await fetch(`${API_URL}${path}`, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  }).catch(() => {
    throw new Error("The server can't be reached.");
  });
  if (response.status === 404 && nullIfMissing) return null as T;
  if (!response.ok) throw new Error(`The server returned an error (${response.status}).`);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export function toQuery(params: Record<string, string | number | undefined>) {
  const entries = Object.entries(params).filter(([, value]) => value !== undefined && value !== "" && value !== "all");
  return entries.length ? `?${new URLSearchParams(entries.map(([key, value]) => [key, String(value)]))}` : "";
}
