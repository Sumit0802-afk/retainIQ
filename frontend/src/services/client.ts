import { setSession } from "@/lib/session";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

/** Sample data is the default until the FastAPI endpoints exist. */
export const isMock = process.env.NEXT_PUBLIC_DATA_SOURCE !== "api";

export class ApiError extends Error {
  constructor(message: string, public readonly status: number, public readonly field?: string) {
    super(message);
  }
}

/** These replies carry a sentence written for the person using the website. */
const READABLE = [400, 401, 403, 409, 429, 500, 502, 503];

async function toError(response: Response) {
  const detail = READABLE.includes(response.status) ? (await response.json().catch(() => null))?.detail : undefined;
  if (typeof detail?.message === "string") return new ApiError(detail.message, response.status, detail.field);
  return new ApiError(typeof detail === "string" ? detail : `The server returned an error (${response.status}).`, response.status);
}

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
    // Sends the login cookie.
    credentials: "include",
    // The browser sets the type itself for files, because it adds a boundary.
    headers: body === undefined || body instanceof FormData ? undefined : { "Content-Type": "application/json" },
    body: body === undefined || body instanceof FormData ? body : JSON.stringify(body),
  }).catch(() => {
    throw new Error(`The server can't be reached.${process.env.NODE_ENV === "development" ? " Close the RetainIQ windows, then double-click Start RetainIQ." : ""}`);
  });
  if (response.status === 404 && nullIfMissing) return null as T;
  if (response.status === 401) setSession({ status: "signed-out" });
  if (!response.ok) throw await toError(response);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export function toQuery(params: Record<string, string | number | undefined>) {
  const entries = Object.entries(params).filter(([, value]) => value !== undefined && value !== "" && value !== "all");
  return entries.length ? `?${new URLSearchParams(entries.map(([key, value]) => [key, String(value)]))}` : "";
}
