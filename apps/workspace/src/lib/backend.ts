/** Server-side access to the backend API. */

const DEFAULT_API_URL = "http://127.0.0.1:8000";
const TIMEOUT_MS = 2000;

export type BackendStatus = "connected" | "unreachable";

export function apiUrl(env: Record<string, string | undefined> = process.env): string {
  return (env.WORKSPACE_API_URL || DEFAULT_API_URL).replace(/\/+$/, "");
}

/** Ask the API's liveness endpoint. This says nothing about the API's own dependencies. */
export async function getBackendStatus(
  baseUrl: string = apiUrl(),
  fetchImpl: typeof fetch = fetch,
): Promise<BackendStatus> {
  try {
    const response = await fetchImpl(`${baseUrl}/health`, {
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (!response.ok) return "unreachable";
    const body: unknown = await response.json();
    const alive =
      typeof body === "object" && body !== null && "status" in body && body.status === "ok";
    return alive ? "connected" : "unreachable";
  } catch {
    return "unreachable";
  }
}
