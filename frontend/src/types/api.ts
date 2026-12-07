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

export interface FeedbackNotice {
  kind: "success" | "integrity" | "domain" | "error";
  title: string;
  message: string;
  field?: string | null;
  constraint?: string | null;
  suggestion?: string | null;
  timestamp: string;
}

export interface OperationLogEntry {
  id: string;
  operation: "CREATE" | "UPDATE" | "DELETE" | "ERROR";
  entity: string;
  summary: string;
  timestamp: string;
}

// ---------------------------------------------------------------------------
// SQL Relacional
// ---------------------------------------------------------------------------

export interface UsuarioSQL {
  cpf: string;
  nome: string;
  data_nascimento: string | null;
  email: string[] | null;
  telefone: string[] | null;
  login: string | null;
  senha: string | null;
}

export interface ProfessorSQL {
  mat_professor: string;
  cpf: string | null;
  departamento: string | null;
  formacao: string | null;
  data_admissao: string | null;
  tipo_jornada_trabalho: string | null;
  salario: number | null;
}

export interface TurmaSQL {
  id_turma: number;
  cod_disc: string;
  numero: number | null;
  ano: number | null;
  semestre: number | null;
}

export interface LecionaSQL {
  id_turma: number;
  mat_professor: string;
}

export interface SqlReferencias {
  departamentos: Array<{ cod_depto: string; nome: string }>;
  disciplinas: Array<{ cod_disc: string; nome: string }>;
  semestres: Array<{ ano: number; semestre: number }>;
  formacoes: string[];
  jornadas: string[];
}

// ---------------------------------------------------------------------------
// NoSQL MongoDB
// ---------------------------------------------------------------------------

export interface UsuarioNoSQL {
  id?: string | null;
  cpf: string;
  nome: string;
  data_nascimento: string | null;
  email: string[] | null;
  telefone: string[] | null;
  login: string | null;
  senha: string | null;
}

export interface CursoNoSQL {
  id?: string | null;
  codigo: string;
  nome: string;
  grau: string | null;
  turno: string;
  campus: string | null;
  nivel: string | null;
}

export interface EstudanteNoSQL {
  id?: string | null;
  matricula: string;
  usuario_cpf: string;
  mc: number | null;
  ano_ingresso: number;
}

export interface VinculoNoSQL {
  id?: string | null;
  id_vinculo: string;
  estudante_matricula: string;
  curso_codigo: string;
  data_entrada: string | null;
  status: string;
  data_saida: string | null;
}

export interface NoSqlConstraintsSummary {
  layers: Array<{ layer: string; description: string }>;
  collections: Record<
    string,
    {
      required: string[];
      unique_indexes: string[];
    }
  >;
  domains: {
    status_vinculo: string[];
    grau: string[];
    turno: string[];
    nivel: string[];
  };
}

// ---------------------------------------------------------------------------
// Data Warehouse (Esquema Estrela)
// ---------------------------------------------------------------------------

export interface DwFilterOptions {
  tables_ready: boolean;
  missing_tables: string[];
  departamentos: Array<{ codigo_sigla: string; nome: string }>;
  disciplinas: Array<{
    codigo: string;
    nome: string;
    departamento_responsavel: string | null;
  }>;
  anos: number[];
  fontes_origem: string[];
}

export interface DwStatusInfo {
  tables_ready: boolean;
  has_data: boolean;
  total_rows_dw: number;
  missing_tables: string[];
  is_local_fallback: boolean;
  database: string;
  message: string;
}

export interface DwSummary {
  total_turmas: number;
  total_matriculados: number;
  total_aprovados: number;
  total_reprovados: number;
  /** null quando nenhuma turma do filtro tem nota (ex.: só turmas dos CSVs da UFS) */
  taxa_aprovacao: number | null;
  taxa_reprovacao: number | null;
  media_geral: number | null;
}

export interface DwSemesterPoint {
  ano: number;
  periodo: number;
  rotulo_semestre: string;
  total_turmas: number;
  total_matriculados: number;
  total_aprovados: number;
  total_reprovados: number;
  /** null quando nenhuma turma do filtro tem nota (ex.: só turmas dos CSVs da UFS) */
  taxa_aprovacao: number | null;
  taxa_reprovacao: number | null;
  media_notas: number | null;
}

export interface DwDepartmentStats {
  codigo_sigla: string;
  nome: string;
  total_turmas: number;
  total_matriculados: number;
  total_aprovados: number;
  total_reprovados: number;
  /** null quando nenhuma turma do filtro tem nota (ex.: só turmas dos CSVs da UFS) */
  taxa_aprovacao: number | null;
  taxa_reprovacao: number | null;
  media_notas: number | null;
}

export interface DwDisciplineStats {
  codigo: string;
  nome: string;
  departamento: string;
  total_turmas: number;
  total_matriculados: number;
  total_aprovados: number;
  total_reprovados: number;
  /** null quando nenhuma turma do filtro tem nota (ex.: só turmas dos CSVs da UFS) */
  taxa_aprovacao: number | null;
  taxa_reprovacao: number | null;
  media_notas: number | null;
}

export interface DwOverviewResponse {
  dw_status: DwStatusInfo;
  summary: DwSummary;
  by_semester: DwSemesterPoint[];
  by_department: DwDepartmentStats[];
  by_discipline: DwDisciplineStats[];
}

export interface DwFactRow {
  id_fato: number;
  semestre: string;
  departamento: string;
  cod_disciplina: string;
  disciplina: string;
  professor: string;
  codigo_turma: string | null;
  fonte_origem: string | null;
  num_discentes_matriculados: number | null;
  media_notas: number | null;
  num_aprovados: number | null;
  num_reprovados: number | null;
}
