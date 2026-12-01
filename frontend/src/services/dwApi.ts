import { apiRequest } from "./api";
import type { DwFactRow, DwFilterOptions, DwOverviewResponse } from "../types/api";

export interface DwQueryParams {
  departamento?: string;
  disciplina?: string;
  ano_inicio?: number;
  ano_fim?: number;
  fonte_origem?: string;
  limit?: number;
}

function toQueryString(params: DwQueryParams): string {
  const qs = new URLSearchParams();
  if (params.departamento) qs.set("departamento", params.departamento);
  if (params.disciplina) qs.set("disciplina", params.disciplina);
  if (params.ano_inicio !== undefined) qs.set("ano_inicio", String(params.ano_inicio));
  if (params.ano_fim !== undefined) qs.set("ano_fim", String(params.ano_fim));
  if (params.fonte_origem) qs.set("fonte_origem", params.fonte_origem);
  if (params.limit !== undefined) qs.set("limit", String(params.limit));
  const raw = qs.toString();
  return raw ? `?${raw}` : "";
}

export const dwApi = {
  getFilters: () => apiRequest<DwFilterOptions>("/api/dw/filters"),
  getOverview: (params: DwQueryParams) =>
    apiRequest<DwOverviewResponse>(`/api/dw/overview${toQueryString(params)}`),
  getTurmas: (params: DwQueryParams) =>
    apiRequest<DwFactRow[]>(`/api/dw/turmas${toQueryString(params)}`),
};
