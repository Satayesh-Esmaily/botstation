import { ApiError, apiGet } from "./api";

export type HealthResponse = {
  status: "ok";
  app: string;
  version: string;
  environment: string;
};

export type ReadinessResponse = {
  status: "ready" | "unavailable";
  checks: Record<string, "ok" | "error">;
};

export function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiGet<HealthResponse>("/api/v1/health", signal);
}

/** Can the API reach the services it needs? The API answers 503 when one of them is down. */
export async function getReadiness(signal?: AbortSignal): Promise<ReadinessResponse> {
  try {
    return await apiGet<ReadinessResponse>("/api/v1/health/ready", signal);
  } catch (error) {
    if (error instanceof ApiError && error.status === 503) {
      return { status: "unavailable", checks: { database: "error" } };
    }
    throw error;
  }
}