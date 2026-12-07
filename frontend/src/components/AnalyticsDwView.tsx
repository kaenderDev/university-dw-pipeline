import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Award,
  BookOpen,
  Loader2,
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
  // Na primeira carga o período vai do primeiro ao último ano que existe no DW
  const periodoIniciado = useRef(false);
  // Ignora respostas de requisições antigas que cheguem depois de uma mais nova
  const ultimaRequisicao = useRef(0);
  const [factRows, setFactRows] = useState<DwFactRow[]>([]);

  const visibleDisciplinas = useMemo(() => {
    if (!departamento) return filters.disciplinas;
    return filters.disciplinas.filter(
      (d) => !d.departamento_responsavel || d.departamento_responsavel === departamento
    );
  }, [departamento, filters.disciplinas]);

  const loadAnalytics = useCallback(async () => {
    const requisicao = ++ultimaRequisicao.current;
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
      if (requisicao !== ultimaRequisicao.current) return;
      setFilters(filterData);
      if (!periodoIniciado.current && filterData.tables_ready && filterData.anos.length > 0) {
        periodoIniciado.current = true;
        setAnoInicio(Math.min(...filterData.anos));
        setAnoFim(Math.max(...filterData.anos));
      }
      setOverview(overviewData);
      setFactRows(turmasData);
    } catch (err) {
      setNotice(toFeedbackNotice(err));
    } finally {
      if (requisicao === ultimaRequisicao.current) setLoading(false);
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
    setAnoInicio(Math.min(...filters.anos));
    setAnoFim(Math.max(...filters.anos));
    setFonteOrigem("");
  };

  const summary = overview?.summary;
  const dwStatus = overview?.dw_status;
  const semesterData = overview?.by_semester ?? [];
  const departmentData = overview?.by_department ?? [];
  // Só turmas com nota (Postgres e MongoDB) entram nos gráficos de aprovação e média:
  // os CSVs da UFS não trazem notas.
  const departmentRates = departmentData.filter((d) => d.taxa_aprovacao != null);
  const avaliados = (summary?.total_aprovados ?? 0) + (summary?.total_reprovados ?? 0);

  return (
    <div>
      <AlertBanner notice={notice} onDismiss={() => setNotice(null)} />

      {/* Filtros & Cabeçalho */}
      <section className="card" style={{ marginBottom: "1rem" }}>
        <div className="card-header">
          <div>
            <h2 className="card-title">
              Analytics Data Warehouse (Esquema Estrela)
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
            <span className="form-label">Ano Início</span>
            <select
              className="form-select"
              value={anoInicio}
              onChange={(e) => setAnoInicio(Number(e.target.value))}
            >
              {filters.anos.map((year) => (
                <option key={year} value={year}>
                  {year}
                </option>
              ))}
            </select>
          </label>

          <label className="form-field">
            <span className="form-label">Ano Fim</span>
            <select
              className="form-select"
              value={anoFim}
              onChange={(e) => setAnoFim(Number(e.target.value))}
            >
              {filters.anos.map((year) => (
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

      {loading && (
        <div className="alert-box integrity" role="status" style={{ display: "flex", gap: "0.6rem", alignItems: "center" }}>
          <Loader2 size={18} className="spin" />
          <span>
            Atualizando as métricas do DW para {Math.min(anoInicio, anoFim)}–{Math.max(anoInicio, anoFim)}… a
            consulta no RDS leva alguns segundos.
          </span>
        </div>
      )}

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
      <section
        className="grid-4"
        style={{ marginBottom: "1rem", opacity: loading ? 0.45 : 1, transition: "opacity 0.2s" }}
      >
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
            {summary?.taxa_aprovacao != null ? `${summary.taxa_aprovacao.toFixed(1)}%` : "—"}
          </div>
          <div style={{ fontSize: "0.76rem", color: "var(--rose-600)" }}>
            {summary?.taxa_reprovacao != null
              ? `Reprovação: ${summary.taxa_reprovacao.toFixed(1)}% · ${avaliados} aluno(s) com nota`
              : "Nenhuma turma com nota neste filtro"}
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
            Média ponderada por discentes com nota
          </div>
        </div>
      </section>

      {/* Gráficos Principais: todos os semestres do filtro (2017 a 2026).
          Barras = volume (todas as fontes); linha = nota, só onde existe nota. */}
      <div
        className="grid-2"
        style={{ marginBottom: "1rem", opacity: loading ? 0.45 : 1, transition: "opacity 0.2s" }}
      >
        <section className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Matriculados e Taxa de Aprovação por Semestre</h3>
              <p className="card-subtitle">
                Barras: matriculados de todas as fontes. Linha: aprovação dos alunos com nota (só a Parte 1 tem notas; os CSVs da UFS não têm).
              </p>
            </div>
          </div>
          {semesterData.length === 0 ? (
            <div className="empty-state">Sem dados semestrais para os filtros selecionados.</div>
          ) : (
            <div style={{ width: "100%", height: 300 }}>
              <ResponsiveContainer>
                <ComposedChart data={semesterData} margin={{ top: 10, right: 8, left: 0, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="rotulo_semestre" fontSize={11} interval="preserveStartEnd" />
                  <YAxis
                    yAxisId="vol"
                    fontSize={11}
                    tickFormatter={(v: number) => (v >= 1000 ? `${Math.round(v / 1000)}k` : String(v))}
                  />
                  <YAxis yAxisId="taxa" orientation="right" domain={[0, 100]} unit="%" fontSize={11} />
                  <Tooltip
                    formatter={(value, rawName) => {
                      const name = String(rawName);
                      return value == null
                        ? ["sem nota", name]
                        : name.includes("%")
                          ? [`${Number(value).toFixed(1)}%`, name]
                          : [Number(value).toLocaleString("pt-BR"), name];
                    }}
                  />
                  <Legend />
                  <Bar yAxisId="vol" dataKey="total_matriculados" name="Matriculados" fill="#93c5fd" radius={[4, 4, 0, 0]} />
                  <Line
                    yAxisId="taxa"
                    type="monotone"
                    dataKey="taxa_aprovacao"
                    name="Aprovação (%)"
                    stroke="#059669"
                    strokeWidth={2.5}
                    dot={{ r: 5, fill: "#059669" }}
                    connectNulls={false}
                    isAnimationActive={false}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        <section className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Turmas e Média de Notas por Semestre</h3>
              <p className="card-subtitle">
                Barras: turmas de todas as fontes. Linha: média ponderada das notas, onde existe nota.
              </p>
            </div>
          </div>
          {semesterData.length === 0 ? (
            <div className="empty-state">Sem dados semestrais para os filtros selecionados.</div>
          ) : (
            <div style={{ width: "100%", height: 300 }}>
              <ResponsiveContainer>
                <ComposedChart data={semesterData} margin={{ top: 10, right: 8, left: 0, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="rotulo_semestre" fontSize={11} interval="preserveStartEnd" />
                  <YAxis yAxisId="vol" fontSize={11} />
                  <YAxis yAxisId="nota" orientation="right" domain={[0, 10]} fontSize={11} />
                  <Tooltip
                    formatter={(value, rawName) => {
                      const name = String(rawName);
                      return value == null
                        ? ["sem nota", name]
                        : name === "Média de Notas"
                          ? [Number(value).toFixed(2), name]
                          : [Number(value).toLocaleString("pt-BR"), name];
                    }}
                  />
                  <Legend />
                  <Bar yAxisId="vol" dataKey="total_turmas" name="Turmas" fill="#c7d2fe" radius={[4, 4, 0, 0]} />
                  <Line
                    yAxisId="nota"
                    type="monotone"
                    dataKey="media_notas"
                    name="Média de Notas"
                    stroke="#2563eb"
                    strokeWidth={2.5}
                    dot={{ r: 5, fill: "#1d4ed8" }}
                    connectNulls={false}
                    isAnimationActive={false}
                  />
                </ComposedChart>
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
            <p className="card-subtitle">Aprovação e reprovação dos departamentos com turmas com nota</p>
          </div>
        </div>
        {departmentRates.length === 0 ? (
          <div className="empty-state">Nenhum departamento com turmas com nota neste filtro.</div>
        ) : (
          <div style={{ width: "100%", height: 280 }}>
            <ResponsiveContainer>
              <BarChart data={departmentRates} margin={{ top: 10, right: 16, left: 0, bottom: 8 }}>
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
