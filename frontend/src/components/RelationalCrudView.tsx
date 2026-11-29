import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Pencil, Plus, RefreshCw, Trash2, Zap } from "lucide-react";
import { sqlApi, toFeedbackNotice } from "../services/crudApi";
import type {
  FeedbackNotice,
  LecionaSQL,
  OperationLogEntry,
  ProfessorSQL,
  SqlReferencias,
  TurmaSQL,
  UsuarioSQL,
} from "../types/api";
import { AlertBanner } from "./AlertBanner";
import { OperationLogCard } from "./OperationLogCard";

type SqlEntityTab = "usuarios" | "professores" | "turmas" | "leciona";

function splitCsv(raw: string): string[] | null {
  const items = raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  return items.length > 0 ? items : null;
}

function nowTime(): string {
  return new Date().toLocaleTimeString("pt-BR");
}

export function RelationalCrudView() {
  const [entityTab, setEntityTab] = useState<SqlEntityTab>("usuarios");
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<FeedbackNotice | null>(null);
  const [highlightKey, setHighlightKey] = useState<string | null>(null);
  const [logs, setLogs] = useState<OperationLogEntry[]>([]);

  const [usuarios, setUsuarios] = useState<UsuarioSQL[]>([]);
  const [professores, setProfessores] = useState<ProfessorSQL[]>([]);
  const [turmas, setTurmas] = useState<TurmaSQL[]>([]);
  const [leciona, setLeciona] = useState<LecionaSQL[]>([]);
  const [refs, setRefs] = useState<SqlReferencias>({
    departamentos: [],
    disciplinas: [],
    semestres: [],
    formacoes: ["Graduação", "Especialização", "Mestrado", "Doutorado"],
    jornadas: ["20h", "40h", "DE"],
  });

  // Usuário form state
  const [editingCpf, setEditingCpf] = useState<string | null>(null);
  const [uCpf, setUCpf] = useState("");
  const [uNome, setUNome] = useState("");
  const [uNasc, setUNasc] = useState("");
  const [uEmails, setUEmails] = useState("");
  const [uTels, setUTels] = useState("");
  const [uLogin, setULogin] = useState("");
  const [uSenha, setUSenha] = useState("");

  // Professor form state
  const [editingMat, setEditingMat] = useState<string | null>(null);
  const [pMat, setPMat] = useState("");
  const [pCpf, setPCpf] = useState("");
  const [pDepto, setPDepto] = useState("DCOMP");
  const [pFormacao, setPFormacao] = useState("Doutorado");
  const [pAdmissao, setPAdmissao] = useState("");
  const [pJornada, setPJornada] = useState("DE");
  const [pSalario, setPSalario] = useState("");

  // Turma form state
  const [editingTurmaId, setEditingTurmaId] = useState<number | null>(null);
  const [tDisc, setTDisc] = useState("");
  const [tNumero, setTNumero] = useState("1");
  const [tAno, setTAno] = useState("2026");
  const [tSemestre, setTSemestre] = useState("1");
  const [tAttachProf, setTAttachProf] = useState("");

  // Leciona form state
  const [editingLecionaKey, setEditingLecionaKey] = useState<{
    id_turma: number;
    mat_professor: string;
  } | null>(null);
  const [lTurmaId, setLTurmaId] = useState("");
  const [lMatProf, setLMatProf] = useState("");

  const pushLog = useCallback(
    (operation: OperationLogEntry["operation"], entity: string, summary: string) => {
      setLogs((prev) => [
        {
          id: `${Date.now()}-${Math.random()}`,
          operation,
          entity,
          summary,
          timestamp: nowTime(),
        },
        ...prev.slice(0, 7),
      ]);
    },
    []
  );

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [uList, pList, tList, lList, refData] = await Promise.all([
        sqlApi.listUsuarios(),
        sqlApi.listProfessores(),
        sqlApi.listTurmas(),
        sqlApi.listLeciona(),
        sqlApi.getReferencias(),
      ]);
      setUsuarios(uList);
      setProfessores(pList);
      setTurmas(tList);
      setLeciona(lList);
      setRefs(refData);
      if (!tDisc && refData.disciplinas.length > 0) {
        setTDisc(refData.disciplinas[0].cod_disc);
      }
      if (!pDepto && refData.departamentos.length > 0) {
        setPDepto(refData.departamentos[0].cod_depto);
      }
    } catch (err) {
      setNotice(toFeedbackNotice(err));
    } finally {
      setLoading(false);
    }
  }, [pDepto, tDisc]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const markSuccess = (
    operation: "CREATE" | "UPDATE" | "DELETE",
    entity: string,
    summary: string,
    rowKey: string
  ) => {
    setNotice({
      kind: "success",
      title: `${entity} ${operation === "CREATE" ? "cadastrado(a)" : operation === "UPDATE" ? "atualizado(a)" : "removido(a)"} com sucesso`,
      message: summary,
      timestamp: nowTime(),
    });
    setHighlightKey(rowKey);
    pushLog(operation, entity, summary);
  };

  // ---------------------------------------------------------------------------
  // Handlers: Usuário
  // ---------------------------------------------------------------------------
  const resetUsuarioForm = () => {
    setEditingCpf(null);
    setUCpf("");
    setUNome("");
    setUNasc("");
    setUEmails("");
    setUTels("");
    setULogin("");
    setUSenha("");
  };

  const handleSubmitUsuario = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      if (editingCpf) {
        const updated = await sqlApi.updateUsuario(editingCpf, {
          nome: uNome,
          data_nascimento: uNasc || null,
          email: splitCsv(uEmails),
          telefone: splitCsv(uTels),
          login: uLogin.trim() || null,
          ...(uSenha ? { senha: uSenha } : {}),
        });
        await loadAll();
        markSuccess("UPDATE", "Usuário SQL", `CPF ${updated.cpf} (${updated.nome})`, updated.cpf);
        resetUsuarioForm();
      } else {
        const created = await sqlApi.createUsuario({
          cpf: uCpf,
          nome: uNome,
          data_nascimento: uNasc || null,
          email: splitCsv(uEmails),
          telefone: splitCsv(uTels),
          login: uLogin.trim() || null,
          senha: uSenha || null,
        });
        await loadAll();
        markSuccess("CREATE", "Usuário SQL", `CPF ${created.cpf} (${created.nome})`, created.cpf);
        resetUsuarioForm();
      }
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Usuário SQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteUsuario = async (cpf: string) => {
    setSubmitting(true);
    try {
      const removed = await sqlApi.deleteUsuario(cpf);
      await loadAll();
      markSuccess("DELETE", "Usuário SQL", `CPF ${removed.cpf} removido`, removed.cpf);
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Usuário SQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Handlers: Professor
  // ---------------------------------------------------------------------------
  const resetProfessorForm = () => {
    setEditingMat(null);
    setPMat("");
    setPCpf("");
    setPDepto(refs.departamentos[0]?.cod_depto ?? "");
    setPFormacao("Doutorado");
    setPAdmissao("");
    setPJornada("DE");
    setPSalario("");
  };

  const handleSubmitProfessor = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const payload: Partial<ProfessorSQL> = {
        cpf: pCpf.trim() || null,
        departamento: pDepto.trim() || null,
        formacao: pFormacao || null,
        data_admissao: pAdmissao || null,
        tipo_jornada_trabalho: pJornada || null,
        salario: pSalario.trim() ? Number(pSalario) : null,
      };
      if (editingMat) {
        const updated = await sqlApi.updateProfessor(editingMat, payload);
        await loadAll();
        markSuccess("UPDATE", "Professor SQL", `Matrícula ${updated.mat_professor}`, updated.mat_professor);
        resetProfessorForm();
      } else {
        const created = await sqlApi.createProfessor({
          mat_professor: pMat,
          ...payload,
        });
        await loadAll();
        markSuccess("CREATE", "Professor SQL", `Matrícula ${created.mat_professor}`, created.mat_professor);
        resetProfessorForm();
      }
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Professor SQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteProfessor = async (mat: string) => {
    setSubmitting(true);
    try {
      const removed = await sqlApi.deleteProfessor(mat);
      await loadAll();
      markSuccess("DELETE", "Professor SQL", `Matrícula ${removed.mat_professor} removida`, mat);
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Professor SQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Handlers: Turma
  // ---------------------------------------------------------------------------
  const resetTurmaForm = () => {
    setEditingTurmaId(null);
    setTDisc(refs.disciplinas[0]?.cod_disc ?? "");
    setTNumero("1");
    setTAno("2026");
    setTSemestre("1");
    setTAttachProf("");
  };

  const handleSubmitTurma = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const turmaPayload = {
        cod_disc: tDisc,
        numero: tNumero ? Number(tNumero) : null,
        ano: tAno ? Number(tAno) : null,
        semestre: tSemestre ? Number(tSemestre) : null,
      };
      if (editingTurmaId !== null) {
        const updated = await sqlApi.updateTurma(editingTurmaId, turmaPayload);
        await loadAll();
        markSuccess(
          "UPDATE",
          "Turma SQL",
          `ID #${updated.id_turma} · ${updated.cod_disc} (${updated.ano}.${updated.semestre})`,
          String(updated.id_turma)
        );
        resetTurmaForm();
      } else if (tAttachProf.trim()) {
        const result = await sqlApi.createTurmaComposta(turmaPayload, tAttachProf.trim());
        await loadAll();
        markSuccess(
          "CREATE",
          "Turma + Leciona (Atômico)",
          `Turma #${result.turma.id_turma} (${result.turma.cod_disc}) associada ao professor ${result.leciona.mat_professor}`,
          String(result.turma.id_turma)
        );
        resetTurmaForm();
      } else {
        const created = await sqlApi.createTurma(turmaPayload);
        await loadAll();
        markSuccess(
          "CREATE",
          "Turma SQL",
          `ID #${created.id_turma} · ${created.cod_disc} (${created.ano}.${created.semestre})`,
          String(created.id_turma)
        );
        resetTurmaForm();
      }
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Turma SQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteTurma = async (id: number) => {
    setSubmitting(true);
    try {
      const removed = await sqlApi.deleteTurma(id);
      await loadAll();
      markSuccess("DELETE", "Turma SQL", `Turma #${removed.id_turma} removida`, String(id));
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Turma SQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Handlers: Leciona
  // ---------------------------------------------------------------------------
  const resetLecionaForm = () => {
    setEditingLecionaKey(null);
    setLTurmaId("");
    setLMatProf("");
  };

  const handleSubmitLeciona = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const idTurma = Number(lTurmaId);
      const matProf = lMatProf.trim();
      if (editingLecionaKey) {
        const updated = await sqlApi.updateLeciona(
          editingLecionaKey.id_turma,
          editingLecionaKey.mat_professor,
          { id_turma: idTurma, mat_professor: matProf }
        );
        await loadAll();
        markSuccess(
          "UPDATE",
          "Leciona SQL",
          `Vínculo Turma #${updated.id_turma} <-> Prof. ${updated.mat_professor}`,
          `${updated.id_turma}-${updated.mat_professor}`
        );
        resetLecionaForm();
      } else {
        const created = await sqlApi.createLeciona({
          id_turma: idTurma,
          mat_professor: matProf,
        });
        await loadAll();
        markSuccess(
          "CREATE",
          "Leciona SQL",
          `Turma #${created.id_turma} associada ao Prof. ${created.mat_professor}`,
          `${created.id_turma}-${created.mat_professor}`
        );
        resetLecionaForm();
      }
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Leciona SQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteLeciona = async (idTurma: number, matProf: string) => {
    setSubmitting(true);
    try {
      await sqlApi.deleteLeciona(idTurma, matProf);
      await loadAll();
      markSuccess(
        "DELETE",
        "Leciona SQL",
        `Vínculo (${idTurma}, ${matProf}) removido`,
        `${idTurma}-${matProf}`
      );
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Leciona SQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <AlertBanner notice={notice} onDismiss={() => setNotice(null)} />

      <div className="card" style={{ marginBottom: "1rem" }}>
        <div className="card-header">
          <div>
            <h2 className="card-title">Parte 1 · CRUD Relacional (PostgreSQL / SQLService)</h2>
            <p className="card-subtitle">
              Manipulação transacional das tabelas usuario, professor, turma e leciona com atualização imediata.
            </p>
          </div>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => void loadAll()}
            disabled={loading}
          >
            <RefreshCw size={14} className={loading ? "spin" : ""} />
            Recarregar Tabelas
          </button>
        </div>

        <div className="subtabs" role="tablist">
          {(
            [
              ["usuarios", `Usuários (${usuarios.length})`],
              ["professores", `Professores (${professores.length})`],
              ["turmas", `Turmas (${turmas.length})`],
              ["leciona", `Leciona (${leciona.length})`],
            ] as Array<[SqlEntityTab, string]>
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={`subtab ${entityTab === key ? "active" : ""}`}
              onClick={() => setEntityTab(key)}
            >
              {label}
            </button>
          ))}
        </div>

        {/* -------------------- USUÁRIOS -------------------- */}
        {entityTab === "usuarios" && (
          <div className="grid-2" style={{ alignItems: "start" }}>
            <form onSubmit={handleSubmitUsuario} className="card" style={{ background: "var(--bg-subtle)" }}>
              <div className="card-header" style={{ marginBottom: "0.75rem" }}>
                <h3 className="card-title" style={{ fontSize: "0.95rem" }}>
                  {editingCpf ? `Editando Usuário (${editingCpf})` : "Novo Usuário (SQL)"}
                </h3>
                {editingCpf && (
                  <button type="button" className="btn btn-sm" onClick={resetUsuarioForm}>
                    Cancelar Edição
                  </button>
                )}
              </div>
              <div className="form-grid">
                <label className="form-field">
                  <span className="form-label">CPF * (até 13 dígitos)</span>
                  <input
                    className="form-input"
                    required
                    disabled={editingCpf !== null}
                    placeholder="111.111.111-00"
                    value={uCpf}
                    onChange={(e) => setUCpf(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Nome completo *</span>
                  <input
                    className="form-input"
                    required
                    placeholder="Prof. Maria Silva"
                    value={uNome}
                    onChange={(e) => setUNome(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Data de Nascimento</span>
                  <input
                    type="date"
                    className="form-input"
                    value={uNasc}
                    onChange={(e) => setUNasc(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Login (Unique)</span>
                  <input
                    className="form-input"
                    placeholder="maria.silva"
                    value={uLogin}
                    onChange={(e) => setULogin(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">E-mails (separados por vírgula)</span>
                  <input
                    className="form-input"
                    placeholder="maria@ufs.br, m@email.com"
                    value={uEmails}
                    onChange={(e) => setUEmails(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Telefones (separados por vírgula)</span>
                  <input
                    className="form-input"
                    placeholder="79999990000"
                    value={uTels}
                    onChange={(e) => setUTels(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Senha</span>
                  <input
                    type="password"
                    className="form-input"
                    placeholder={editingCpf ? "Manter atual se vazio" : "Opcional"}
                    value={uSenha}
                    onChange={(e) => setUSenha(e.target.value)}
                  />
                </label>
              </div>
              <div style={{ marginTop: "0.9rem", display: "flex", gap: "0.5rem" }}>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  <Plus size={15} />
                  {editingCpf ? "Salvar Alterações" : "Cadastrar Usuário"}
                </button>
              </div>
            </form>

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>CPF</th>
                    <th>Nome</th>
                    <th>Login</th>
                    <th>E-mail(s)</th>
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {usuarios.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="empty-state">
                        Nenhum usuário cadastrado.
                      </td>
                    </tr>
                  ) : (
                    usuarios.map((u) => (
                      <tr
                        key={u.cpf}
                        className={highlightKey === u.cpf ? "row-highlight" : ""}
                      >
                        <td><code>{u.cpf}</code></td>
                        <td>{u.nome}</td>
                        <td>{u.login || "—"}</td>
                        <td>{u.email?.join(", ") || "—"}</td>
                        <td style={{ whiteSpace: "nowrap" }}>
                          <button
                            type="button"
                            className="btn btn-sm"
                            style={{ marginRight: "0.35rem" }}
                            onClick={() => {
                              setEditingCpf(u.cpf);
                              setUCpf(u.cpf);
                              setUNome(u.nome);
                              setUNasc(u.data_nascimento || "");
                              setUEmails(u.email?.join(", ") || "");
                              setUTels(u.telefone?.join(", ") || "");
                              setULogin(u.login || "");
                              setUSenha("");
                            }}
                          >
                            <Pencil size={13} />
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-danger"
                            onClick={() => void handleDeleteUsuario(u.cpf)}
                            disabled={submitting}
                          >
                            <Trash2 size={13} />
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* -------------------- PROFESSORES -------------------- */}
        {entityTab === "professores" && (
          <div className="grid-2" style={{ alignItems: "start" }}>
            <form onSubmit={handleSubmitProfessor} className="card" style={{ background: "var(--bg-subtle)" }}>
              <div className="card-header" style={{ marginBottom: "0.75rem" }}>
                <h3 className="card-title" style={{ fontSize: "0.95rem" }}>
                  {editingMat ? `Editando Professor (${editingMat})` : "Novo Professor (SQL)"}
                </h3>
                {editingMat && (
                  <button type="button" className="btn btn-sm" onClick={resetProfessorForm}>
                    Cancelar
                  </button>
                )}
              </div>
              <div className="form-grid">
                <label className="form-field">
                  <span className="form-label">Matrícula * (máx. 7 chars)</span>
                  <input
                    className="form-input"
                    required
                    disabled={editingMat !== null}
                    placeholder="P999"
                    value={pMat}
                    onChange={(e) => setPMat(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">CPF do Usuário (FK)</span>
                  <input
                    className="form-input"
                    list="sql-usuarios-cpfs"
                    placeholder="Selecione ou digite CPF"
                    value={pCpf}
                    onChange={(e) => setPCpf(e.target.value)}
                  />
                  <datalist id="sql-usuarios-cpfs">
                    {usuarios.map((u) => (
                      <option key={u.cpf} value={u.cpf}>
                        {u.nome}
                      </option>
                    ))}
                  </datalist>
                </label>
                <label className="form-field">
                  <span className="form-label">Departamento (FK)</span>
                  <input
                    className="form-input"
                    list="sql-deptos"
                    placeholder="DCOMP"
                    value={pDepto}
                    onChange={(e) => setPDepto(e.target.value)}
                  />
                  <datalist id="sql-deptos">
                    {refs.departamentos.map((d) => (
                      <option key={d.cod_depto} value={d.cod_depto}>
                        {d.nome}
                      </option>
                    ))}
                  </datalist>
                </label>
                <label className="form-field">
                  <span className="form-label">Formação</span>
                  <select
                    className="form-select"
                    value={pFormacao}
                    onChange={(e) => setPFormacao(e.target.value)}
                  >
                    {refs.formacoes.map((f) => (
                      <option key={f} value={f}>{f}</option>
                    ))}
                  </select>
                </label>
                <label className="form-field">
                  <span className="form-label">Jornada</span>
                  <select
                    className="form-select"
                    value={pJornada}
                    onChange={(e) => setPJornada(e.target.value)}
                  >
                    {refs.jornadas.map((j) => (
                      <option key={j} value={j}>{j}</option>
                    ))}
                  </select>
                </label>
                <label className="form-field">
                  <span className="form-label">Data de Admissão</span>
                  <input
                    type="date"
                    className="form-input"
                    value={pAdmissao}
                    onChange={(e) => setPAdmissao(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Salário (R$)</span>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    className="form-input"
                    placeholder="5500.00"
                    value={pSalario}
                    onChange={(e) => setPSalario(e.target.value)}
                  />
                </label>
              </div>
              <div style={{ marginTop: "0.9rem" }}>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  <Plus size={15} />
                  {editingMat ? "Salvar Alterações" : "Cadastrar Professor"}
                </button>
              </div>
            </form>

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Matrícula</th>
                    <th>CPF</th>
                    <th>Depto</th>
                    <th>Formação</th>
                    <th>Jornada</th>
                    <th>Salário</th>
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {professores.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="empty-state">
                        Nenhum professor cadastrado.
                      </td>
                    </tr>
                  ) : (
                    professores.map((p) => (
                      <tr
                        key={p.mat_professor}
                        className={highlightKey === p.mat_professor ? "row-highlight" : ""}
                      >
                        <td><code>{p.mat_professor}</code></td>
                        <td>{p.cpf || "—"}</td>
                        <td><span className="badge badge-blue">{p.departamento || "—"}</span></td>
                        <td>{p.formacao || "—"}</td>
                        <td>{p.tipo_jornada_trabalho || "—"}</td>
                        <td>{p.salario != null ? `R$ ${p.salario.toFixed(2)}` : "—"}</td>
                        <td style={{ whiteSpace: "nowrap" }}>
                          <button
                            type="button"
                            className="btn btn-sm"
                            style={{ marginRight: "0.35rem" }}
                            onClick={() => {
                              setEditingMat(p.mat_professor);
                              setPMat(p.mat_professor);
                              setPCpf(p.cpf || "");
                              setPDepto(p.departamento || "");
                              setPFormacao(p.formacao || "Doutorado");
                              setPAdmissao(p.data_admissao || "");
                              setPJornada(p.tipo_jornada_trabalho || "DE");
                              setPSalario(p.salario != null ? String(p.salario) : "");
                            }}
                          >
                            <Pencil size={13} />
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-danger"
                            onClick={() => void handleDeleteProfessor(p.mat_professor)}
                            disabled={submitting}
                          >
                            <Trash2 size={13} />
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* -------------------- TURMAS -------------------- */}
        {entityTab === "turmas" && (
          <div className="grid-2" style={{ alignItems: "start" }}>
            <form onSubmit={handleSubmitTurma} className="card" style={{ background: "var(--bg-subtle)" }}>
              <div className="card-header" style={{ marginBottom: "0.75rem" }}>
                <h3 className="card-title" style={{ fontSize: "0.95rem" }}>
                  {editingTurmaId !== null ? `Editando Turma #${editingTurmaId}` : "Nova Turma (SQL)"}
                </h3>
                {editingTurmaId !== null && (
                  <button type="button" className="btn btn-sm" onClick={resetTurmaForm}>
                    Cancelar
                  </button>
                )}
              </div>
              <div className="form-grid">
                <label className="form-field">
                  <span className="form-label">Disciplina * (FK)</span>
                  <input
                    className="form-input"
                    required
                    list="sql-disciplinas"
                    placeholder="COMP0311"
                    value={tDisc}
                    onChange={(e) => setTDisc(e.target.value)}
                  />
                  <datalist id="sql-disciplinas">
                    {refs.disciplinas.map((d) => (
                      <option key={d.cod_disc} value={d.cod_disc}>
                        {d.nome}
                      </option>
                    ))}
                  </datalist>
                </label>
                <label className="form-field">
                  <span className="form-label">Número da Turma</span>
                  <input
                    type="number"
                    min="1"
                    className="form-input"
                    value={tNumero}
                    onChange={(e) => setTNumero(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Ano (FK Semestre)</span>
                  <input
                    type="number"
                    className="form-input"
                    value={tAno}
                    onChange={(e) => setTAno(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Semestre (FK Semestre)</span>
                  <input
                    type="number"
                    min="1"
                    max="2"
                    className="form-input"
                    value={tSemestre}
                    onChange={(e) => setTSemestre(e.target.value)}
                  />
                </label>
                {editingTurmaId === null && (
                  <label className="form-field" style={{ gridColumn: "1 / -1" }}>
                    <span className="form-label">
                      Associar Professor na mesma transação atômica (opcional)
                    </span>
                    <input
                      className="form-input"
                      list="sql-profs-mat"
                      placeholder="Ex: P100 (deixe vazio para criar só a turma)"
                      value={tAttachProf}
                      onChange={(e) => setTAttachProf(e.target.value)}
                    />
                    <datalist id="sql-profs-mat">
                      {professores.map((p) => (
                        <option key={p.mat_professor} value={p.mat_professor}>
                          {p.departamento} · {p.formacao}
                        </option>
                      ))}
                    </datalist>
                  </label>
                )}
              </div>
              <div style={{ marginTop: "0.9rem" }}>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  {tAttachProf.trim() && editingTurmaId === null ? (
                    <Zap size={15} />
                  ) : (
                    <Plus size={15} />
                  )}
                  {editingTurmaId !== null
                    ? "Salvar Alterações"
                    : tAttachProf.trim()
                      ? "Criar Turma + Leciona (Atômico)"
                      : "Cadastrar Turma"}
                </button>
              </div>
            </form>

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Disciplina</th>
                    <th>Nº</th>
                    <th>Período</th>
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {turmas.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="empty-state">
                        Nenhuma turma cadastrada.
                      </td>
                    </tr>
                  ) : (
                    turmas.map((t) => (
                      <tr
                        key={t.id_turma}
                        className={highlightKey === String(t.id_turma) ? "row-highlight" : ""}
                      >
                        <td><code>#{t.id_turma}</code></td>
                        <td><span className="badge badge-blue">{t.cod_disc}</span></td>
                        <td>{t.numero ?? "—"}</td>
                        <td>{t.ano && t.semestre ? `${t.ano}.${t.semestre}` : "—"}</td>
                        <td style={{ whiteSpace: "nowrap" }}>
                          <button
                            type="button"
                            className="btn btn-sm"
                            style={{ marginRight: "0.35rem" }}
                            onClick={() => {
                              setEditingTurmaId(t.id_turma);
                              setTDisc(t.cod_disc);
                              setTNumero(t.numero != null ? String(t.numero) : "");
                              setTAno(t.ano != null ? String(t.ano) : "");
                              setTSemestre(t.semestre != null ? String(t.semestre) : "");
                              setTAttachProf("");
                            }}
                          >
                            <Pencil size={13} />
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-danger"
                            onClick={() => void handleDeleteTurma(t.id_turma)}
                            disabled={submitting}
                          >
                            <Trash2 size={13} />
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* -------------------- LECIONA -------------------- */}
        {entityTab === "leciona" && (
          <div className="grid-2" style={{ alignItems: "start" }}>
            <form onSubmit={handleSubmitLeciona} className="card" style={{ background: "var(--bg-subtle)" }}>
              <div className="card-header" style={{ marginBottom: "0.75rem" }}>
                <h3 className="card-title" style={{ fontSize: "0.95rem" }}>
                  {editingLecionaKey
                    ? `Editando Vínculo (${editingLecionaKey.id_turma}, ${editingLecionaKey.mat_professor})`
                    : "Novo Vínculo Leciona (PK Composta)"}
                </h3>
                {editingLecionaKey && (
                  <button type="button" className="btn btn-sm" onClick={resetLecionaForm}>
                    Cancelar
                  </button>
                )}
              </div>
              <div className="form-grid">
                <label className="form-field">
                  <span className="form-label">ID da Turma * (FK)</span>
                  <input
                    type="number"
                    required
                    list="sql-turmas-ids"
                    className="form-input"
                    placeholder="1"
                    value={lTurmaId}
                    onChange={(e) => setLTurmaId(e.target.value)}
                  />
                  <datalist id="sql-turmas-ids">
                    {turmas.map((t) => (
                      <option key={t.id_turma} value={t.id_turma}>
                        {t.cod_disc} ({t.ano}.{t.semestre})
                      </option>
                    ))}
                  </datalist>
                </label>
                <label className="form-field">
                  <span className="form-label">Matrícula do Professor * (FK)</span>
                  <input
                    required
                    list="sql-leciona-profs"
                    className="form-input"
                    placeholder="P100"
                    value={lMatProf}
                    onChange={(e) => setLMatProf(e.target.value)}
                  />
                  <datalist id="sql-leciona-profs">
                    {professores.map((p) => (
                      <option key={p.mat_professor} value={p.mat_professor}>
                        {p.departamento}
                      </option>
                    ))}
                  </datalist>
                </label>
              </div>
              <div style={{ marginTop: "0.9rem" }}>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  <Plus size={15} />
                  {editingLecionaKey ? "Atualizar Vínculo" : "Associar Professor à Turma"}
                </button>
              </div>
            </form>

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID Turma</th>
                    <th>Matrícula Professor</th>
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {leciona.length === 0 ? (
                    <tr>
                      <td colSpan={3} className="empty-state">
                        Nenhum vínculo em leciona.
                      </td>
                    </tr>
                  ) : (
                    leciona.map((item) => {
                      const compositeKey = `${item.id_turma}-${item.mat_professor}`;
                      return (
                        <tr
                          key={compositeKey}
                          className={highlightKey === compositeKey ? "row-highlight" : ""}
                        >
                          <td><code>#{item.id_turma}</code></td>
                          <td><span className="badge badge-blue">{item.mat_professor}</span></td>
                          <td style={{ whiteSpace: "nowrap" }}>
                            <button
                              type="button"
                              className="btn btn-sm"
                              style={{ marginRight: "0.35rem" }}
                              onClick={() => {
                                setEditingLecionaKey(item);
                                setLTurmaId(String(item.id_turma));
                                setLMatProf(item.mat_professor);
                              }}
                            >
                              <Pencil size={13} />
                            </button>
                            <button
                              type="button"
                              className="btn btn-sm btn-danger"
                              onClick={() =>
                                void handleDeleteLeciona(item.id_turma, item.mat_professor)
                              }
                              disabled={submitting}
                            >
                              <Trash2 size={13} />
                            </button>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      <OperationLogCard entries={logs} title="Evidência em Tempo Real · PostgreSQL (Parte 1)" />
    </div>
  );
}
