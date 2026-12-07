import { ApiClientError, apiRequest } from "./api";
import type {
  CursoNoSQL,
  EstudanteNoSQL,
  FeedbackNotice,
  LecionaSQL,
  NoSqlConstraintsSummary,
  ProfessorSQL,
  SqlReferencias,
  TurmaSQL,
  UsuarioNoSQL,
  UsuarioSQL,
  VinculoNoSQL,
} from "../types/api";

export function toFeedbackNotice(err: unknown): FeedbackNotice {
  const timestamp = new Date().toLocaleTimeString("pt-BR");
  if (err instanceof ApiClientError) {
    const kind =
      err.errorType === "integrity_error"
        ? "integrity"
        : err.errorType === "domain_error" || err.errorType === "validation_error"
          ? "domain"
          : "error";
    return {
      kind,
      title: err.title,
      message: err.message,
      field: err.field,
      constraint: err.constraint,
      suggestion: err.suggestion,
      timestamp,
    };
  }
  return {
    kind: "error",
    title: "Falha na operação",
    message: err instanceof Error ? err.message : "Erro inesperado ao comunicar com a API.",
    timestamp,
  };
}

// ---------------------------------------------------------------------------
// SQL Relacional
// ---------------------------------------------------------------------------

export const sqlApi = {
  getReferencias: () => apiRequest<SqlReferencias>("/api/sql/referencias"),

  listUsuarios: () => apiRequest<UsuarioSQL[]>("/api/sql/usuarios"),
  createUsuario: (body: Partial<UsuarioSQL>) =>
    apiRequest<UsuarioSQL>("/api/sql/usuarios", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateUsuario: (cpf: string, body: Partial<UsuarioSQL>) =>
    apiRequest<UsuarioSQL>(`/api/sql/usuarios/${encodeURIComponent(cpf)}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  deleteUsuario: (cpf: string) =>
    apiRequest<UsuarioSQL>(`/api/sql/usuarios/${encodeURIComponent(cpf)}`, {
      method: "DELETE",
    }),

  listProfessores: () => apiRequest<ProfessorSQL[]>("/api/sql/professores"),
  createProfessor: (body: Partial<ProfessorSQL>) =>
    apiRequest<ProfessorSQL>("/api/sql/professores", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateProfessor: (mat: string, body: Partial<ProfessorSQL>) =>
    apiRequest<ProfessorSQL>(`/api/sql/professores/${encodeURIComponent(mat)}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  deleteProfessor: (mat: string) =>
    apiRequest<ProfessorSQL>(`/api/sql/professores/${encodeURIComponent(mat)}`, {
      method: "DELETE",
    }),

  listTurmas: () => apiRequest<TurmaSQL[]>("/api/sql/turmas"),
  createTurma: (body: Partial<TurmaSQL>) =>
    apiRequest<TurmaSQL>("/api/sql/turmas", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  createTurmaComposta: (turma: Partial<TurmaSQL>, mat_professor: string) =>
    apiRequest<{ turma: TurmaSQL; leciona: LecionaSQL }>("/api/sql/turmas/composto", {
      method: "POST",
      body: JSON.stringify({ turma, mat_professor }),
    }),
  updateTurma: (id: number, body: Partial<TurmaSQL>) =>
    apiRequest<TurmaSQL>(`/api/sql/turmas/${id}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  deleteTurma: (id: number) =>
    apiRequest<TurmaSQL>(`/api/sql/turmas/${id}`, {
      method: "DELETE",
    }),

  listLeciona: () => apiRequest<LecionaSQL[]>("/api/sql/leciona"),
  createLeciona: (body: LecionaSQL) =>
    apiRequest<LecionaSQL>("/api/sql/leciona", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateLeciona: (idTurma: number, matProf: string, body: Partial<LecionaSQL>) =>
    apiRequest<LecionaSQL>(
      `/api/sql/leciona/${idTurma}/${encodeURIComponent(matProf)}`,
      {
        method: "PUT",
        body: JSON.stringify(body),
      }
    ),
  deleteLeciona: (idTurma: number, matProf: string) =>
    apiRequest<LecionaSQL>(
      `/api/sql/leciona/${idTurma}/${encodeURIComponent(matProf)}`,
      {
        method: "DELETE",
      }
    ),
};

// ---------------------------------------------------------------------------
// NoSQL MongoDB
// ---------------------------------------------------------------------------

export const nosqlApi = {
  getConstraints: () => apiRequest<NoSqlConstraintsSummary>("/api/nosql/constraints"),
  seedSample: () =>
    apiRequest<Record<string, number>>("/api/nosql/seed", { method: "POST" }),
  clearAll: () =>
    apiRequest<Record<string, number>>("/api/nosql/limpar", { method: "POST" }),

  listUsuarios: () => apiRequest<UsuarioNoSQL[]>("/api/nosql/usuarios"),
  createUsuario: (body: Partial<UsuarioNoSQL>) =>
    apiRequest<UsuarioNoSQL>("/api/nosql/usuarios", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateUsuario: (cpf: string, body: Partial<UsuarioNoSQL>) =>
    apiRequest<UsuarioNoSQL>(`/api/nosql/usuarios/${encodeURIComponent(cpf)}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  deleteUsuario: (cpf: string) =>
    apiRequest<UsuarioNoSQL>(`/api/nosql/usuarios/${encodeURIComponent(cpf)}`, {
      method: "DELETE",
    }),

  listCursos: () => apiRequest<CursoNoSQL[]>("/api/nosql/cursos"),
  createCurso: (body: Partial<CursoNoSQL>) =>
    apiRequest<CursoNoSQL>("/api/nosql/cursos", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateCurso: (codigo: string, body: Partial<CursoNoSQL>) =>
    apiRequest<CursoNoSQL>(`/api/nosql/cursos/${encodeURIComponent(codigo)}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  deleteCurso: (codigo: string) =>
    apiRequest<CursoNoSQL>(`/api/nosql/cursos/${encodeURIComponent(codigo)}`, {
      method: "DELETE",
    }),

  listEstudantes: () => apiRequest<EstudanteNoSQL[]>("/api/nosql/estudantes"),
  createEstudante: (body: Partial<EstudanteNoSQL>) =>
    apiRequest<EstudanteNoSQL>("/api/nosql/estudantes", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateEstudante: (matricula: string, body: Partial<EstudanteNoSQL>) =>
    apiRequest<EstudanteNoSQL>(
      `/api/nosql/estudantes/${encodeURIComponent(matricula)}`,
      {
        method: "PUT",
        body: JSON.stringify(body),
      }
    ),
  deleteEstudante: (matricula: string) =>
    apiRequest<EstudanteNoSQL>(
      `/api/nosql/estudantes/${encodeURIComponent(matricula)}`,
      {
        method: "DELETE",
      }
    ),

  listVinculos: () => apiRequest<VinculoNoSQL[]>("/api/nosql/vinculos"),
  createVinculo: (body: Partial<VinculoNoSQL>) =>
    apiRequest<VinculoNoSQL>("/api/nosql/vinculos", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateVinculo: (idVinculo: string, body: Partial<VinculoNoSQL>) =>
    apiRequest<VinculoNoSQL>(
      `/api/nosql/vinculos/${encodeURIComponent(idVinculo)}`,
      {
        method: "PUT",
        body: JSON.stringify(body),
      }
    ),
  deleteVinculo: (idVinculo: string) =>
    apiRequest<VinculoNoSQL>(
      `/api/nosql/vinculos/${encodeURIComponent(idVinculo)}`,
      {
        method: "DELETE",
      }
    ),
};
