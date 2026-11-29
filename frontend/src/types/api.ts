export type AppTab = "relational" | "nosql" | "analytics";

export interface DatabaseStatus {
  key: "postgres_operacional" | "mongodb" | "postgres_dw";
  label: string;
  role: string;
  engine: "postgresql" | "sqlite" | "mongodb" | "in-memory";
  database: string;
  connected: boolean;
  is_local_fallback: boolean;
  mode: string;
  latency_ms: number;
  fallback_reason: string | null;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  any_fallback: boolean;
  checked_at: string;
  databases: DatabaseStatus[];
}

export interface ApiErrorPayload {
  error_type?:
    | "integrity_error"
    | "domain_error"
    | "not_found"
    | "validation_error"
    | "service_error"
    | string;
  title?: string;
  message?: string;
  field?: string | null;
  constraint?: string | null;
  suggestion?: string | null;
  detail?: unknown;
}
