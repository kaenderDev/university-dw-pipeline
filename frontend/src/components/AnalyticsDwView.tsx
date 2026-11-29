import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Award,
  BookOpen,
  Database,
  FilterX,
  Info,
  RefreshCw,
  TrendingUp,
  Users,
} from "lucide-react";
import { toFeedbackNotice } from "../services/crudApi";
import { dwApi } from "../services/dwApi";
import type {
  DwFactRow,
  DwFilterOptions,
  DwOverviewResponse,
  FeedbackNotice,
} from "../types/api";
import { AlertBanner } from "./AlertBanner";

export function AnalyticsDwView() {
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState<FeedbackNotice | null>(null);

  const [departamento, setDepartamento] = useState("");
  const [disciplina, setDisciplina] = useState("");
  const [anoInicio, setAnoInicio] = useState(2020);
  const [anoFim, setAnoFim] = useState(2026);
  const [fonteOrigem, setFonteOrigem] = useState("");

  const [filters, setFilters] = useState<DwFilterOptions>({
    tables_ready: false,
    missing_tables: [],
    departamentos: [],
    disciplinas: [],
    anos: [2020, 2021, 2022, 2023, 2024, 2025, 2026],
    fontes_origem: [],
  });
  const [overview, setOverview] = useState<DwOverviewResponse | null>(null);
  const [factRows, setFactRows] = useState<DwFactRow[]>([]);

  const visibleDisciplinas = useMemo(() => {
    if (!departamento) return filters.disciplinas;
    return filters.disciplinas.filter(
      (d) => !d.departamento_responsavel || d.departamento_responsavel === departamento
    );
  }, [departamento, filters.disciplinas]);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    try {
      const safeInicio = Math.min(anoInicio, anoFim);
      const safeFim = Math.max(anoInicio, anoFim);
      const query = {
        departamento: departamento || undefined,
        disciplina: disciplina || undefined,
        ano_inicio: safeInicio,
        ano_fim: safeFim,
        fonte_origem: fonteOrigem || undefined,
      };
      const [filterData, overviewData, turmasData] = await Promise.all([
        dwApi.getFilters(),
        dwApi.getOverview(query),
        dwApi.getTurmas({ ...query, limit: 50 }),
      ]);
      setFilters(filterData);
      setOverview(overviewData);
      setFactRows(turmasData);
    } catch (err) {
      setNotice(toFeedbackNotice(err));
    } finally {
      setLoading(false);
    }
  }, [anoFim, anoInicio, departamento, disciplina, fonteOrigem]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const handleDepartamentoChange = (value: string) => {
    setDepartamento(value);
    if (value && disciplina) {
      const stillMatches = filters.disciplinas.some(
        (d) =>
          d.codigo === disciplina &&
          (!d.departamento_responsavel || d.departamento_responsavel === value)
      );
      if (!stillMatches) {
        setDisciplina("");
      }
    }
  };

  const handleClearFilters = () => {
    setDepartamento("");
    setDisciplina("");
    setAnoInicio(2020);
    setAnoFim(2026);
    setFonteOrigem("");
  };

  const summary = overview?.summary;
  const dwStatus = overview?.dw_status;
  const semesterData = overview?.by_semester ?? [];
  const departmentData = overview?.by_department ?? [];

  return (
    <div>
      <AlertBanner notice={notice} onDismiss={() => setNotice(null)} />

      {/* Filtros & Cabeçalho */}
      <section className="card" style={{ marginBottom: "1rem" }}>
        <div className="card-header">
          <div>
            <h2 className="card-title">
              Parte 3 · Analytics Data Warehouse (Esquema Estrela)
            </h2>
            <p className="card-subtitle">
              Métricas reais de fato_turma e dimensões (dim_semestre, dim_departamento, dim_disciplina, dim_professor) carregadas pelo Apache Hop.
            </p>
          </div>
          <div style={{ display: "flex", gap: "0.5rem" }}>
            <button
              type="button"
              className="btn btn-sm"
              onClick={handleClearFilters}
              disabled={loading}
            >
              <FilterX size={14} />
              Limpar Filtros
            </button>
            <button
              type="button"
              className="btn btn-sm btn-primary"
              onClick={() => void loadAnalytics()}
              disabled={loading}
            >
              <RefreshCw size={14} className={loading ? "spin" : ""} />
              Atualizar DW
            </button>
          </div>
        </div>

        <div className="form-grid">
          <label className="form-field">
            <span className="form-label">Departamento (dim_departamento)</span>
            <select
              className="form-select"
              value={departamento}
              onChange={(e) => handleDepartamentoChange(e.target.value)}
            >
              <option value="">Todos os departamentos</option>
              {filters.departamentos.map((d) => (
                <option key={d.codigo_sigla} value={d.codigo_sigla}>
                  {d.codigo_sigla} — {d.nome}
                </option>
              ))}
            </select>
          </label>

          <label className="form-field">
            <span className="form-label">Disciplina (dim_disciplina)</span>
            <select
              className="form-select"
              value={disciplina}
              onChange={(e) => setDisciplina(e.target.value)}
            >
              <option value="">Todas as disciplinas</option>
              {visibleDisciplinas.map((disc) => (
                <option key={disc.codigo} value={disc.codigo}>
                  {disc.codigo} — {disc.nome}
                </option>
              ))}
            </select>
          </label>

          <label className="form-field">
            <span className="form-label">Ano Início (2020–2026)</span>
            <select
              className="form-select"
              value={anoInicio}
              onChange={(e) => setAnoInicio(Number(e.target.value))}
            >
              {[2020, 2021, 2022, 2023, 2024, 2025, 2026].map((year) => (
                <option key={year} value={year}>
                  {year}
                </option>
              ))}
            </select>
          </label>

          <label className="form-field">
            <span className="form-label">Ano Fim (2020–2026)</span>
            <select
              className="form-select"
              value={anoFim}
              onChange={(e) => setAnoFim(Number(e.target.value))}
            >
              {[2020, 2021, 2022, 2023, 2024, 2025, 2026].map((year) => (
                <option key={year} value={year}>
                  {year}
                </option>
              ))}
            </select>
          </label>

          <label className="form-field">
            <span className="form-label">Fonte Origem (ETL)</span>
            <select
              className="form-select"
              value={fonteOrigem}
              onChange={(e) => setFonteOrigem(e.target.value)}
            >
              <option value="">Todas as fontes</option>
              {filters.fontes_origem.map((src) => (
                <option key={src} value={src}>
                  {src}
                </option>
              ))}
            </select>
          </label>
        </div>
      </section>

      {/* Banner informativo caso o DW ainda não tenha carga do Apache Hop */}
      {dwStatus && (!dwStatus.tables_ready || !dwStatus.has_data) && (
        <div className="alert-box integrity">
          <div style={{ display: "flex", gap: "0.75rem", alignItems: "flex-start" }}>
            <Info size={20} style={{ flexShrink: 0, marginTop: "2px" }} />
            <div>
              <strong>Data Warehouse aguardando carga real via Apache Hop</strong>
              <p style={{ margin: "0.2rem 0", fontSize: "0.86rem" }}>
                {dwStatus.message}
              </p>
              <span style={{ fontSize: "0.78rem", opacity: 0.85 }}>
                Banco conectado: <code>{dwStatus.database}</code> (
                {dwStatus.is_local_fallback ? "Fallback Local SQLite" : "PostgreSQL AWS RDS"}).
                Nenhuma métrica sintética foi exibida.
              </span>
            </div>
          </div>
        </div>
      )}

      {/* KPIs */}
      <section className="grid-4" style={{ marginBottom: "1rem" }}>
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", color: "var(--text-muted)", fontSize: "0.8rem" }}>
            <span>Turmas Analisadas</span>
            <BookOpen size={16} />
          </div>
          <div style={{ fontSize: "1.65rem", fontWeight: 700, marginTop: "0.35rem" }}>
            {summary?.total_turmas ?? 0}
          </div>
          <div style={{ fontSize: "0.76rem", color: "var(--text-secondary)" }}>
            Registros filtrados em fato_turma
          </div>
        </div>

        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", color: "var(--text-muted)", fontSize: "0.8rem" }}>
            <span>Discentes Matriculados</span>
            <Users size={16} />
          </div>
          <div style={{ fontSize: "1.65rem", fontWeight: 700, marginTop: "0.35rem" }}>
            {summary?.total_matriculados ?? 0}
          </div>
          <div style={{ fontSize: "0.76rem", color: "var(--text-secondary)" }}>
            {summary?.total_aprovados ?? 0} aprovados · {summary?.total_reprovados ?? 0} reprovados
          </div>
        </div>

        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", color: "var(--emerald-600)", fontSize: "0.8rem" }}>
            <span>Taxa de Aprovação / Reprovação</span>
            <TrendingUp size={16} />
          </div>
          <div style={{ fontSize: "1.65rem", fontWeight: 700, marginTop: "0.35rem", color: "var(--emerald-600)" }}>
            {summary ? `${summary.taxa_aprovacao.toFixed(1)}%` : "0.0%"}
          </div>
          <div style={{ fontSize: "0.76rem", color: "var(--rose-600)" }}>
            Reprovação: {summary ? `${summary.taxa_reprovacao.toFixed(1)}%` : "0.0%"}
          </div>
        </div>

        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", color: "var(--brand-600)", fontSize: "0.8rem" }}>
            <span>Média Geral de Notas</span>
            <Award size={16} />
          </div>
          <div style={{ fontSize: "1.65rem", fontWeight: 700, marginTop: "0.35rem", color: "var(--brand-700)" }}>
            {summary?.media_geral != null ? summary.media_geral.toFixed(2) : "—"}
          </div>
          <div style={{ fontSize: "0.76rem", color: "var(--text-secondary)" }}>
            Média ponderada por discentes
          </div>
        </div>
      </section>

      {/* Gráficos Principais */}
      <div className="grid-2" style={{ marginBottom: "1rem" }}>
        <section className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Taxa de Aprovação vs. Reprovação por Semestre</h3>
              <p className="card-subtitle">Percentuais calculados sobre fato_turma (2020–2026)</p>
            </div>
          </div>
          {semesterData.length === 0 ? (
            <div className="empty-state">Sem dados semestrais para os filtros selecionados.</div>
          ) : (
            <div style={{ width: "100%", height: 300 }}>
              <ResponsiveContainer>
                <BarChart data={semesterData} margin={{ top: 10, right: 16, left: 0, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="rotulo_semestre" fontSize={12} />
                  <YAxis domain={[0, 100]} unit="%" fontSize={12} />
                  <Tooltip
                    formatter={(value: number, name: string) => [
                      `${Number(value).toFixed(2)}%`,
                      name,
                    ]}
                  />
                  <Legend />
                  <Bar
                    dataKey="taxa_aprovacao"
                    name="Aprovação (%)"
                    fill="#10b981"
                    radius={[4, 4, 0, 0]}
                  />
                  <Bar
                    dataKey="taxa_reprovacao"
                    name="Reprovação (%)"
                    fill="#f43f5e"
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        <section className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Média de Notas por Semestre (2020–2026)</h3>
              <p className="card-subtitle">Evolução temporal da nota média ponderada</p>
            </div>
          </div>
          {semesterData.length === 0 ? (
            <div className="empty-state">Sem série temporal de notas para os filtros atuais.</div>
          ) : (
            <div style={{ width: "100%", height: 300 }}>
              <ResponsiveContainer>
                <AreaChart data={semesterData} margin={{ top: 10, right: 16, left: 0, bottom: 8 }}>
                  <defs>
                    <linearGradient id="notaGradient" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#2563eb" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#2563eb" stopOpacity={0.03} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="rotulo_semestre" fontSize={12} />
                  <YAxis domain={[0, 10]} fontSize={12} />
                  <Tooltip
                    formatter={(value: number) => [Number(value).toFixed(2), "Média de Notas"]}
                  />
                  <Area
                    type="monotone"
                    dataKey="media_notas"
                    name="Média de Notas"
                    stroke="#2563eb"
                    strokeWidth={2.5}
                    fill="url(#notaGradient)"
                    dot={{ r: 4, fill: "#1d4ed8" }}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>
      </div>

      {/* Comparativo por Departamento */}
      <section className="card" style={{ marginBottom: "1rem" }}>
        <div className="card-header">
          <div>
            <h3 className="card-title">Desempenho Consolidado por Departamento</h3>
            <p className="card-subtitle">Comparativo de aprovação, reprovação e volume de turmas</p>
          </div>
        </div>
        {departmentData.length === 0 ? (
          <div className="empty-state">Nenhum departamento encontrado no DW para este filtro.</div>
        ) : (
          <div style={{ width: "100%", height: 280 }}>
            <ResponsiveContainer>
              <BarChart data={departmentData} margin={{ top: 10, right: 16, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="codigo_sigla" fontSize={12} />
                <YAxis domain={[0, 100]} unit="%" fontSize={12} />
                <Tooltip
                  formatter={(value: number, name: string) => [
                    `${Number(value).toFixed(2)}%`,
                    name,
                  ]}
                />
                <Legend />
                <Bar dataKey="taxa_aprovacao" name="Aprovação (%)" fill="#059669" radius={[4, 4, 0, 0]} />
                <Bar dataKey="taxa_reprovacao" name="Reprovação (%)" fill="#e11d48" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>

      {/* Tabela detalhada fato_turma */}
      <section className="card">
        <div className="card-header">
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <Database size={17} />
            <h3 className="card-title">Detalhamento de Registros (fato_turma + Dimensões)</h3>
          </div>
          <span className="badge badge-blue">{factRows.length} linha(s) exibida(s)</span>
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Semestre</th>
                <th>Depto</th>
                <th>Disciplina</th>
                <th>Professor</th>
                <th>Turma</th>
                <th>Fonte ETL</th>
                <th>Matric.</th>
                <th>Aprov.</th>
                <th>Reprov.</th>
                <th>Média</th>
              </tr>
            </thead>
            <tbody>
              {factRows.length === 0 ? (
                <tr>
                  <td colSpan={10} className="empty-state">
                    Nenhum registro em fato_turma para os filtros aplicados.
                  </td>
                </tr>
              ) : (
                factRows.map((row) => (
                  <tr key={row.id_fato}>
                    <td><code>{row.semestre}</code></td>
                    <td><span className="badge badge-blue">{row.departamento}</span></td>
                    <td>
                      <strong>{row.cod_disciplina}</strong> · {row.disciplina}
                    </td>
                    <td>{row.professor}</td>
                    <td>{row.codigo_turma || "—"}</td>
                    <td><span className="badge badge-violet">{row.fonte_origem || "—"}</span></td>
                    <td>{row.num_discentes_matriculados ?? "—"}</td>
                    <td style={{ color: "var(--emerald-600)", fontWeight: 600 }}>
                      {row.num_aprovados ?? "—"}
                    </td>
                    <td style={{ color: "var(--rose-600)", fontWeight: 600 }}>
                      {row.num_reprovados ?? "—"}
                    </td>
                    <td>
                      {row.media_notas != null ? row.media_notas.toFixed(2) : "—"}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
