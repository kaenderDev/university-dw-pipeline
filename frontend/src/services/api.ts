import type { ApiErrorPayload, HealthResponse } from "../types/api";

export class ApiClientError extends Error {
  status: number;
  errorType: string;
  title: string;
  field: string | null;
  constraint: string | null;
  suggestion: string | null;

  constructor(status: number, payload: ApiErrorPayload, fallbackMessage: string) {
    const message = payload.message || fallbackMessage;
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.errorType = payload.error_type || "service_error";
    this.title = payload.title || "Erro na operação";
    this.field = payload.field ?? null;
    this.constraint = payload.constraint ?? null;
    this.suggestion = payload.suggestion ?? null;
  }
}

export async function apiRequest<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  const response = await fetch(path, {
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers ?? {}),
    },
    ...options,
  });

  const text = await response.text();
  let parsed: unknown = null;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = { message: text };
    }
  }

  if (!response.ok) {
    const raw = (parsed && typeof parsed === "object" ? parsed : {}) as Record<
      string,
      unknown
    >;
    const detail = raw.detail;

    if (detail && typeof detail === "object" && !Array.isArray(detail)) {
      const payload = detail as ApiErrorPayload;
      throw new ApiClientError(
        response.status,
        payload,
        payload.message || `Erro HTTP ${response.status}`
      );
    }

    if (Array.isArray(detail)) {
      const firstIssue = detail[0] as
        | { loc?: unknown[]; msg?: string }
        | undefined;
      const fieldPath = Array.isArray(firstIssue?.loc)
        ? firstIssue.loc.slice(1).join(".")
        : null;
      throw new ApiClientError(
        response.status,
        {
          error_type: "domain_error",
          title: "Erro de Validação / Domínio",
          message: firstIssue?.msg || "Dados inválidos enviados no formulário.",
          field: fieldPath || null,
          constraint: "Validação Pydantic / Schema",
          suggestion: "Verifique o formato e os valores permitidos do campo.",
        },
        "Dados inválidos."
      );
    }

    const payload: ApiErrorPayload = {
      ...(raw as ApiErrorPayload),
      message:
        typeof detail === "string"
          ? detail
          : (raw.message as string) || `Erro HTTP ${response.status}`,
    };
    throw new ApiClientError(response.status, payload, payload.message || "Erro na API");
  }

  return parsed as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/api/health");
}

export function reconnectDatabases(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/api/health/reconnect", {
    method: "POST",
  });
}
