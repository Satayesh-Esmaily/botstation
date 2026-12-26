/**
 * Base URL of the BotStation API.
 *
 * - NEXT_PUBLIC_API_URL overrides everything (it is baked in at build time).
 * - In development the API runs on its own port, so we default to it.
 * - In production Nginx serves the dashboard and the API from one origin,
 *   so an empty base URL means "same origin" (paths like /api/v1/...).
 */
export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ??
  (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : "");

export class ApiError extends Error {
  readonly status?: number;

  constructor(message: string, status?: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export async function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      signal,
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    // fetch() only rejects on network problems or when the browser blocks the call (e.g. CORS).
    throw new ApiError("Cannot reach the API");
  }

  if (!response.ok) {
    throw new ApiError(`The API answered with HTTP ${response.status}`, response.status);
  }
  return (await response.json()) as T;
}