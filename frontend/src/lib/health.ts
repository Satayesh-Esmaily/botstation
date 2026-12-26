import { apiGet } from "./api";

export type HealthResponse = {
  status: "ok";
  app: string;
  version: string;
  environment: string;
};

export function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiGet<HealthResponse>("/api/v1/health", signal);
}