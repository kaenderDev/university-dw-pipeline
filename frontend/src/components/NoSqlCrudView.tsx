import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Database, Loader2, Pencil, Plus, RefreshCw, ShieldCheck, Trash2, TriangleAlert } from "lucide-react";
import { nosqlApi, toFeedbackNotice } from "../services/crudApi";
import type {
  CursoNoSQL,
  EstudanteNoSQL,
  FeedbackNotice,
  NoSqlConstraintsSummary,
  OperationLogEntry,
  UsuarioNoSQL,
  VinculoNoSQL,
} from "../types/api";
import { AlertBanner } from "./AlertBanner";
import { OperationLogCard } from "./OperationLogCard";

type NoSqlEntityTab = "usuarios" | "estudantes" | "cursos" | "vinculos";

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

export function NoSqlCrudView() {
  const [entityTab, setEntityTab] = useState<NoSqlEntityTab>("usuarios");
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<FeedbackNotice | null>(null);
  const [highlightKey, setHighlightKey] = useState<string | null>(null);
  const [logs, setLogs] = useState<OperationLogEntry[]>([]);
  const [showConstraints, setShowConstraints] = useState(false);

  const [usuarios, setUsuarios] = useState<UsuarioNoSQL[]>([]);
  const [estudantes, setEstudantes] = useState<EstudanteNoSQL[]>([]);
  const [cursos, setCursos] = useState<CursoNoSQL[]>([]);
  const [vinculos, setVinculos] = useState<VinculoNoSQL[]>([]);
  const [constraints, setConstraints] = useState<NoSqlConstraintsSummary | null>(null);

  // Usuário NoSQL form
  const [editingCpf, setEditingCpf] = useState<string | null>(null);
  const [uCpf, setUCpf] = useState("");
  const [uNome, setUNome] = useState("");
  const [uNasc, setUNasc] = useState("");
  const [uEmails, setUEmails] = useState("");
  const [uTels, setUTels] = useState("");
  const [uLogin, setULogin] = useState("");

  // Estudante NoSQL form
  const [editingMatricula, setEditingMatricula] = useState<string | null>(null);
  const [eMat, setEMat] = useState("");
  const [eUsuarioCpf, setEUsuarioCpf] = useState("");
  const [eMc, setEMc] = useState("8.5");
  const [eAno, setEAno] = useState("2024");

  // Curso NoSQL form
  const [editingCurso, setEditingCurso] = useState<string | null>(null);
  const [cCodigo, setCCodigo] = useState("");
  const [cNome, setCNome] = useState("");
  const [cGrau, setCGrau] = useState("Bacharelado");
  const [cTurno, setCTurno] = useState("Vespertino");
  const [cCampus, setCCampus] = useState("São Cristóvão");
  const [cNivel, setCNivel] = useState("Graduação");

  // Vínculo NoSQL form
  const [editingVinculo, setEditingVinculo] = useState<string | null>(null);
  const [vId, setVId] = useState("");
  const [vEstMat, setVEstMat] = useState("");
  const [vCursoCod, setVCursoCod] = useState("");
  const [vEntrada, setVEntrada] = useState("2024-03-01");
  const [vStatus, setVStatus] = useState("Ativo");
  const [vSaida, setVSaida] = useState("");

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
      const [uList, eList, cList, vList, cInfo] = await Promise.all([
        nosqlApi.listUsuarios(),
        nosqlApi.listEstudantes(),
        nosqlApi.listCursos(),
        nosqlApi.listVinculos(),
        nosqlApi.getConstraints(),
      ]);
      setUsuarios(uList);
      setEstudantes(eList);
      setCursos(cList);
      setVinculos(vList);
      setConstraints(cInfo);
    } catch (err) {
      setNotice(toFeedbackNotice(err));
    } finally {
      setLoading(false);
    }
  }, []);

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
      title: `${entity} ${operation === "CREATE" ? "inserido(a)" : operation === "UPDATE" ? "atualizado(a)" : "removido(a)"} no MongoDB`,
      message: summary,
      timestamp: nowTime(),
    });
    setHighlightKey(rowKey);
    pushLog(operation, entity, summary);
  };

  // Aviso para operações demoradas (cada documento é validado em 3 camadas no Mongo da AWS)
  const [operacaoLonga, setOperacaoLonga] = useState<string | null>(null);

  const handleSeedSample = async () => {
    setSubmitting(true);
    setNotice(null);
    setOperacaoLonga(
      "Carregando o script original nas 16 coleções… cada documento passa pelas 3 camadas de validação, então leva cerca de 2 minutos."
    );
    try {
      const counts = await nosqlApi.seedSample();
      await loadAll();
      setNotice({
        kind: "success",
        title: "Script original carregado nas 16 coleções",
        message: `Inseridos: ${Object.values(counts).reduce((total, n) => total + n, 0)} documento(s) (${counts.usuarios} usuário(s), ${counts.estudantes} estudante(s), ${counts.cursos} curso(s), ${counts.vinculos} vínculo(s) e as demais coleções). Linhas que já existiam foram preservadas.`,
        timestamp: nowTime(),
      });
    } catch (err) {
      setNotice(toFeedbackNotice(err));
    } finally {
      setOperacaoLonga(null);
      setSubmitting(false);
    }
  };

  // Confirmação na própria tela (alguns navegadores bloqueiam window.confirm):
  // o primeiro clique arma o botão por alguns segundos e o segundo apaga.
  const [confirmarApagar, setConfirmarApagar] = useState(false);
  useEffect(() => {
    if (!confirmarApagar) return;
    const timer = window.setTimeout(() => setConfirmarApagar(false), 6000);
    return () => window.clearTimeout(timer);
  }, [confirmarApagar]);

  const handleClearAll = async () => {
    if (!confirmarApagar) {
      setConfirmarApagar(true);
      return;
    }
    setConfirmarApagar(false);
    setSubmitting(true);
    setNotice(null);
    setOperacaoLonga("Apagando os documentos das 16 coleções do MongoDB…");
    try {
      const counts = await nosqlApi.clearAll();
      await loadAll();
      const total = Object.values(counts).reduce((soma, n) => soma + n, 0);
      setNotice({
        kind: "success",
        title: "Dados do MongoDB apagados",
        message: `${total} documento(s) removido(s) das 16 coleções. Validadores $jsonSchema e índices únicos continuam ativos.`,
        timestamp: nowTime(),
      });
      pushLog("DELETE", "MongoDB (16 coleções)", `${total} documento(s) removido(s)`);
    } catch (err) {
      setNotice(toFeedbackNotice(err));
    } finally {
      setOperacaoLonga(null);
      setSubmitting(false);
    }
  };

  // Simulações didáticas para evidenciar validação de Integridade e Domínio ao professor
  const simulateInvalidFk = async () => {
    setSubmitting(true);
    try {
      await nosqlApi.createEstudante({
        matricula: "E999",
        usuario_cpf: "99999999999",
        mc: 8.0,
        ano_ingresso: 2025,
      });
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Simulação FK MongoDB", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  const simulateInvalidDomain = async () => {
    setSubmitting(true);
    try {
      await nosqlApi.createVinculo({
        id_vinculo: "V-TESTE-DOM",
        estudante_matricula: estudantes[0]?.matricula ?? "E101",
        curso_codigo: cursos[0]?.codigo ?? "CC-VESP",
        status: "Suspenso",
      });
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Simulação Domínio MongoDB", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  const simulateRestrictDelete = async () => {
    const linkedStudent = estudantes[0];
    if (!linkedStudent) {
      setNotice({
        kind: "integrity",
        title: "Nenhum estudante vinculado para testar RESTRICT",
        message: "Popule os dados de exemplo ou cadastre um usuário vinculado a um estudante.",
        timestamp: nowTime(),
      });
      return;
    }
    setSubmitting(true);
    try {
      await nosqlApi.deleteUsuario(linkedStudent.usuario_cpf);
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Simulação RESTRICT MongoDB", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Handlers: Usuário NoSQL
  // ---------------------------------------------------------------------------
  const resetUsuarioForm = () => {
    setEditingCpf(null);
    setUCpf("");
    setUNome("");
    setUNasc("");
    setUEmails("");
    setUTels("");
    setULogin("");
  };

  const handleSubmitUsuario = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      if (editingCpf) {
        const updated = await nosqlApi.updateUsuario(editingCpf, {
          nome: uNome,
          data_nascimento: uNasc || null,
          email: splitCsv(uEmails),
          telefone: splitCsv(uTels),
          login: uLogin.trim() || null,
        });
        await loadAll();
        markSuccess("UPDATE", "Usuário NoSQL", `CPF ${updated.cpf} (${updated.nome})`, updated.cpf);
        resetUsuarioForm();
      } else {
        const created = await nosqlApi.createUsuario({
          cpf: uCpf,
          nome: uNome,
          data_nascimento: uNasc || null,
          email: splitCsv(uEmails),
          telefone: splitCsv(uTels),
          login: uLogin.trim() || null,
        });
        await loadAll();
        markSuccess("CREATE", "Usuário NoSQL", `CPF ${created.cpf} (${created.nome})`, created.cpf);
        resetUsuarioForm();
      }
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Usuário NoSQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteUsuario = async (cpf: string) => {
    setSubmitting(true);
    try {
      await nosqlApi.deleteUsuario(cpf);
      await loadAll();
      markSuccess("DELETE", "Usuário NoSQL", `CPF ${cpf} removido`, cpf);
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Usuário NoSQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Handlers: Estudante NoSQL
  // ---------------------------------------------------------------------------
  const resetEstudanteForm = () => {
    setEditingMatricula(null);
    setEMat("");
    setEUsuarioCpf("");
    setEMc("8.5");
    setEAno("2024");
  };

  const handleSubmitEstudante = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const payload = {
        usuario_cpf: eUsuarioCpf,
        mc: eMc.trim() !== "" ? Number(eMc) : null,
        ano_ingresso: Number(eAno),
      };
      if (editingMatricula) {
        const updated = await nosqlApi.updateEstudante(editingMatricula, payload);
        await loadAll();
        markSuccess(
          "UPDATE",
          "Estudante NoSQL",
          `Matrícula ${updated.matricula} (CPF ${updated.usuario_cpf})`,
          updated.matricula
        );
        resetEstudanteForm();
      } else {
        const created = await nosqlApi.createEstudante({
          matricula: eMat,
          ...payload,
        });
        await loadAll();
        markSuccess(
          "CREATE",
          "Estudante NoSQL",
          `Matrícula ${created.matricula} vinculada ao CPF ${created.usuario_cpf}`,
          created.matricula
        );
        resetEstudanteForm();
      }
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Estudante NoSQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteEstudante = async (matricula: string) => {
    setSubmitting(true);
    try {
      await nosqlApi.deleteEstudante(matricula);
      await loadAll();
      markSuccess("DELETE", "Estudante NoSQL", `Matrícula ${matricula} removida`, matricula);
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Estudante NoSQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Handlers: Curso NoSQL
  // ---------------------------------------------------------------------------
  const resetCursoForm = () => {
    setEditingCurso(null);
    setCCodigo("");
    setCNome("");
    setCGrau("Bacharelado");
    setCTurno("Vespertino");
    setCCampus("São Cristóvão");
    setCNivel("Graduação");
  };

  const handleSubmitCurso = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const payload = {
        nome: cNome,
        grau: cGrau || null,
        turno: cTurno,
        campus: cCampus.trim() || null,
        nivel: cNivel || null,
      };
      if (editingCurso) {
        const updated = await nosqlApi.updateCurso(editingCurso, payload);
        await loadAll();
        markSuccess("UPDATE", "Curso NoSQL", `${updated.codigo} · ${updated.nome}`, updated.codigo);
        resetCursoForm();
      } else {
        const created = await nosqlApi.createCurso({
          codigo: cCodigo,
          ...payload,
        });
        await loadAll();
        markSuccess("CREATE", "Curso NoSQL", `${created.codigo} · ${created.nome}`, created.codigo);
        resetCursoForm();
      }
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Curso NoSQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteCurso = async (codigo: string) => {
    setSubmitting(true);
    try {
      await nosqlApi.deleteCurso(codigo);
      await loadAll();
      markSuccess("DELETE", "Curso NoSQL", `Curso ${codigo} removido`, codigo);
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Curso NoSQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Handlers: Vínculo NoSQL
  // ---------------------------------------------------------------------------
  const resetVinculoForm = () => {
    setEditingVinculo(null);
    setVId("");
    setVEstMat("");
    setVCursoCod("");
    setVEntrada("2024-03-01");
    setVStatus("Ativo");
    setVSaida("");
  };

  const handleSubmitVinculo = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const payload = {
        estudante_matricula: vEstMat,
        curso_codigo: vCursoCod,
        data_entrada: vEntrada || null,
        status: vStatus,
        data_saida: vSaida || null,
      };
      if (editingVinculo) {
        const updated = await nosqlApi.updateVinculo(editingVinculo, payload);
        await loadAll();
        markSuccess(
          "UPDATE",
          "Vínculo NoSQL",
          `${updated.id_vinculo} -> ${updated.status}`,
          updated.id_vinculo
        );
        resetVinculoForm();
      } else {
        const created = await nosqlApi.createVinculo({
          id_vinculo: vId,
          ...payload,
        });
        await loadAll();
        markSuccess(
          "CREATE",
          "Vínculo NoSQL",
          `${created.id_vinculo} (${created.estudante_matricula} / ${created.curso_codigo})`,
          created.id_vinculo
        );
        resetVinculoForm();
      }
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Vínculo NoSQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteVinculo = async (idVinculo: string) => {
    setSubmitting(true);
    try {
      await nosqlApi.deleteVinculo(idVinculo);
      await loadAll();
      markSuccess("DELETE", "Vínculo NoSQL", `Vínculo ${idVinculo} removido`, idVinculo);
    } catch (err) {
      const fb = toFeedbackNotice(err);
      setNotice(fb);
      pushLog("ERROR", "Vínculo NoSQL", fb.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <AlertBanner notice={notice} onDismiss={() => setNotice(null)} />

      {operacaoLonga && (
        <div className="alert-box integrity" role="status" style={{ display: "flex", gap: "0.6rem", alignItems: "center" }}>
          <Loader2 size={18} className="spin" />
          <span>{operacaoLonga}</span>
        </div>
      )}

      <div className="card" style={{ marginBottom: "1rem" }}>
        <div className="card-header">
          <div>
            <h2 className="card-title">CRUD NoSQL (MongoDB com Restrições Relacionais)</h2>
            <p className="card-subtitle">
              Coleções usuarios, estudantes, cursos e vinculos com validação em 3 camadas (Pydantic, NoSQLService e $jsonSchema/Índices).
            </p>
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "0.45rem" }}>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setShowConstraints((prev) => !prev)}
            >
              <ShieldCheck size={14} />
              {showConstraints ? "Ocultar Regras" : "Ver 3 Camadas de Defesa"}
            </button>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => void handleSeedSample()}
              disabled={submitting}
            >
              <Database size={14} />
              Carregar script original
            </button>
            <button
              type="button"
              className="btn btn-sm btn-danger"
              onClick={() => void handleClearAll()}
              disabled={submitting}
            >
              <Trash2 size={14} />
              {confirmarApagar ? "Clique de novo para APAGAR tudo" : "Apagar dados do MongoDB"}
            </button>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => void loadAll()}
              disabled={loading}
            >
              <RefreshCw size={14} className={loading ? "spin" : ""} />
              Recarregar
            </button>
          </div>
        </div>

        {showConstraints && constraints && (
          <div
            style={{
              marginBottom: "1rem",
              padding: "0.85rem",
              borderRadius: "10px",
              background: "var(--bg-subtle)",
              border: "1px solid var(--border-color)",
            }}
          >
            <div className="grid-3">
              {constraints.layers.map((layer) => (
                <div key={layer.layer} style={{ fontSize: "0.82rem" }}>
                  <strong>{layer.layer}</strong>
                  <p style={{ margin: "0.2rem 0 0", color: "var(--text-secondary)" }}>
                    {layer.description}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Toolbar didática para demonstrar alertas de integridade/domínio ao professor */}
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            gap: "0.5rem",
            padding: "0.6rem 0.8rem",
            borderRadius: "10px",
            background: "var(--amber-50)",
            border: "1px solid var(--amber-border)",
            marginBottom: "1rem",
            fontSize: "0.82rem",
          }}
        >
          <TriangleAlert size={16} color="#92400e" />
          <strong style={{ color: "#78350f" }}>Simular Restrições no MongoDB:</strong>
          <button
            type="button"
            className="btn btn-sm btn-warning"
            onClick={() => void simulateInvalidFk()}
            disabled={submitting}
          >
            Testar FK Inexistente
          </button>
          <button
            type="button"
            className="btn btn-sm btn-warning"
            onClick={() => void simulateInvalidDomain()}
            disabled={submitting}
          >
            Testar Domínio Inválido
          </button>
          <button
            type="button"
            className="btn btn-sm btn-warning"
            onClick={() => void simulateRestrictDelete()}
            disabled={submitting}
          >
            Testar Remoção RESTRICT
          </button>
        </div>

        <div className="subtabs" role="tablist">
          {(
            [
              ["usuarios", `Usuários (${usuarios.length})`],
              ["estudantes", `Estudantes (${estudantes.length})`],
              ["cursos", `Cursos (${cursos.length})`],
              ["vinculos", `Vínculos (${vinculos.length})`],
            ] as Array<[NoSqlEntityTab, string]>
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

        {/* -------------------- USUÁRIOS NOSQL -------------------- */}
        {entityTab === "usuarios" && (
          <div className="grid-2" style={{ alignItems: "start" }}>
            <form onSubmit={handleSubmitUsuario} className="card" style={{ background: "var(--bg-subtle)" }}>
              <div className="card-header" style={{ marginBottom: "0.75rem" }}>
                <h3 className="card-title" style={{ fontSize: "0.95rem" }}>
                  {editingCpf ? `Editando Usuário (${editingCpf})` : "Novo Usuário (MongoDB)"}
                </h3>
                {editingCpf && (
                  <button type="button" className="btn btn-sm" onClick={resetUsuarioForm}>
                    Cancelar
                  </button>
                )}
              </div>
              <div className="form-grid">
                <label className="form-field">
                  <span className="form-label">CPF * (PK / Unique Index)</span>
                  <input
                    className="form-input"
                    required
                    disabled={editingCpf !== null}
                    placeholder="22222222201"
                    value={uCpf}
                    onChange={(e) => setUCpf(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Nome * (Not Null)</span>
                  <input
                    className="form-input"
                    required
                    placeholder="Grace Hopper"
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
                  <span className="form-label">Login (Unique Sparse Index)</span>
                  <input
                    className="form-input"
                    placeholder="grace.hopper"
                    value={uLogin}
                    onChange={(e) => setULogin(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">E-mails (vírgula)</span>
                  <input
                    className="form-input"
                    placeholder="grace@ufs.br"
                    value={uEmails}
                    onChange={(e) => setUEmails(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Telefones (vírgula)</span>
                  <input
                    className="form-input"
                    placeholder="79999990003"
                    value={uTels}
                    onChange={(e) => setUTels(e.target.value)}
                  />
                </label>
              </div>
              <div style={{ marginTop: "0.9rem" }}>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  <Plus size={15} />
                  {editingCpf ? "Salvar Alterações" : "Inserir Documento"}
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
                    <th>E-mails</th>
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {usuarios.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="empty-state">
                        Nenhum documento na coleção usuarios.
                      </td>
                    </tr>
                  ) : (
                    usuarios.map((u) => (
                      <tr key={u.cpf} className={highlightKey === u.cpf ? "row-highlight" : ""}>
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

        {/* -------------------- ESTUDANTES NOSQL -------------------- */}
        {entityTab === "estudantes" && (
          <div className="grid-2" style={{ alignItems: "start" }}>
            <form onSubmit={handleSubmitEstudante} className="card" style={{ background: "var(--bg-subtle)" }}>
              <div className="card-header" style={{ marginBottom: "0.75rem" }}>
                <h3 className="card-title" style={{ fontSize: "0.95rem" }}>
                  {editingMatricula ? `Editando Estudante (${editingMatricula})` : "Novo Estudante (MongoDB)"}
                </h3>
                {editingMatricula && (
                  <button type="button" className="btn btn-sm" onClick={resetEstudanteForm}>
                    Cancelar
                  </button>
                )}
              </div>
              <div className="form-grid">
                <label className="form-field">
                  <span className="form-label">Matrícula * (PK)</span>
                  <input
                    className="form-input"
                    required
                    disabled={editingMatricula !== null}
                    placeholder="E103"
                    value={eMat}
                    onChange={(e) => setEMat(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">CPF do Usuário * (FK usuarios.cpf)</span>
                  <input
                    className="form-input"
                    required
                    list="nosql-usuarios-cpfs"
                    placeholder="Selecione ou digite CPF"
                    value={eUsuarioCpf}
                    onChange={(e) => setEUsuarioCpf(e.target.value)}
                  />
                  <datalist id="nosql-usuarios-cpfs">
                    {usuarios.map((u) => (
                      <option key={u.cpf} value={u.cpf}>
                        {u.nome}
                      </option>
                    ))}
                  </datalist>
                </label>
                <label className="form-field">
                  <span className="form-label">MC (Domínio: 0.0 a 10.0)</span>
                  <input
                    type="number"
                    step="0.1"
                    className="form-input"
                    placeholder="8.5"
                    value={eMc}
                    onChange={(e) => setEMc(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Ano Ingresso * (1950–2100)</span>
                  <input
                    type="number"
                    required
                    className="form-input"
                    value={eAno}
                    onChange={(e) => setEAno(e.target.value)}
                  />
                </label>
              </div>
              <div style={{ marginTop: "0.9rem" }}>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  <Plus size={15} />
                  {editingMatricula ? "Salvar Alterações" : "Inserir Estudante"}
                </button>
              </div>
            </form>

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Matrícula</th>
                    <th>Usuário CPF (FK)</th>
                    <th>MC</th>
                    <th>Ano Ingresso</th>
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {estudantes.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="empty-state">
                        Nenhum documento na coleção estudantes.
                      </td>
                    </tr>
                  ) : (
                    estudantes.map((est) => (
                      <tr
                        key={est.matricula}
                        className={highlightKey === est.matricula ? "row-highlight" : ""}
                      >
                        <td><code>{est.matricula}</code></td>
                        <td><span className="badge badge-violet">{est.usuario_cpf}</span></td>
                        <td>{est.mc != null ? est.mc.toFixed(1) : "—"}</td>
                        <td>{est.ano_ingresso}</td>
                        <td style={{ whiteSpace: "nowrap" }}>
                          <button
                            type="button"
                            className="btn btn-sm"
                            style={{ marginRight: "0.35rem" }}
                            onClick={() => {
                              setEditingMatricula(est.matricula);
                              setEMat(est.matricula);
                              setEUsuarioCpf(est.usuario_cpf);
                              setEMc(est.mc != null ? String(est.mc) : "");
                              setEAno(String(est.ano_ingresso));
                            }}
                          >
                            <Pencil size={13} />
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-danger"
                            onClick={() => void handleDeleteEstudante(est.matricula)}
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

        {/* -------------------- CURSOS NOSQL -------------------- */}
        {entityTab === "cursos" && (
          <div className="grid-2" style={{ alignItems: "start" }}>
            <form onSubmit={handleSubmitCurso} className="card" style={{ background: "var(--bg-subtle)" }}>
              <div className="card-header" style={{ marginBottom: "0.75rem" }}>
                <h3 className="card-title" style={{ fontSize: "0.95rem" }}>
                  {editingCurso ? `Editando Curso (${editingCurso})` : "Novo Curso (MongoDB)"}
                </h3>
                {editingCurso && (
                  <button type="button" className="btn btn-sm" onClick={resetCursoForm}>
                    Cancelar
                  </button>
                )}
              </div>
              <div className="form-grid">
                <label className="form-field">
                  <span className="form-label">Código * (PK)</span>
                  <input
                    className="form-input"
                    required
                    disabled={editingCurso !== null}
                    placeholder="ECOMP-VESP"
                    value={cCodigo}
                    onChange={(e) => setCCodigo(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Nome do Curso *</span>
                  <input
                    className="form-input"
                    required
                    placeholder="Engenharia de Computação"
                    value={cNome}
                    onChange={(e) => setCNome(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Grau</span>
                  <select className="form-select" value={cGrau} onChange={(e) => setCGrau(e.target.value)}>
                    {(constraints?.domains.grau ?? ["Bacharelado", "Licenciatura Plena"]).map((g) => (
                      <option key={g} value={g}>{g}</option>
                    ))}
                  </select>
                </label>
                <label className="form-field">
                  <span className="form-label">Turno *</span>
                  <select className="form-select" value={cTurno} onChange={(e) => setCTurno(e.target.value)}>
                    {(constraints?.domains.turno ?? ["Matutino", "Vespertino", "Noturno", "Turno Indefinido"]).map((t) => (
                      <option key={t} value={t}>{t}</option>
                    ))}
                  </select>
                </label>
                <label className="form-field">
                  <span className="form-label">Campus</span>
                  <input
                    className="form-input"
                    value={cCampus}
                    onChange={(e) => setCCampus(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Nível</span>
                  <select className="form-select" value={cNivel} onChange={(e) => setCNivel(e.target.value)}>
                    {(constraints?.domains.nivel ?? ["Graduação", "Mestrado", "Doutorado", "Lato"]).map((n) => (
                      <option key={n} value={n}>{n}</option>
                    ))}
                  </select>
                </label>
              </div>
              <div style={{ marginTop: "0.9rem" }}>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  <Plus size={15} />
                  {editingCurso ? "Salvar Alterações" : "Inserir Curso"}
                </button>
              </div>
            </form>

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Código</th>
                    <th>Nome</th>
                    <th>Turno</th>
                    <th>Campus</th>
                    <th>Nível</th>
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {cursos.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="empty-state">
                        Nenhum documento na coleção cursos.
                      </td>
                    </tr>
                  ) : (
                    cursos.map((c) => (
                      <tr key={c.codigo} className={highlightKey === c.codigo ? "row-highlight" : ""}>
                        <td><code>{c.codigo}</code></td>
                        <td>{c.nome}</td>
                        <td><span className="badge badge-blue">{c.turno}</span></td>
                        <td>{c.campus || "—"}</td>
                        <td>{c.nivel || "—"}</td>
                        <td style={{ whiteSpace: "nowrap" }}>
                          <button
                            type="button"
                            className="btn btn-sm"
                            style={{ marginRight: "0.35rem" }}
                            onClick={() => {
                              setEditingCurso(c.codigo);
                              setCCodigo(c.codigo);
                              setCNome(c.nome);
                              setCGrau(c.grau || "Bacharelado");
                              setCTurno(c.turno);
                              setCCampus(c.campus || "");
                              setCNivel(c.nivel || "Graduação");
                            }}
                          >
                            <Pencil size={13} />
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-danger"
                            onClick={() => void handleDeleteCurso(c.codigo)}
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

        {/* -------------------- VÍNCULOS NOSQL -------------------- */}
        {entityTab === "vinculos" && (
          <div className="grid-2" style={{ alignItems: "start" }}>
            <form onSubmit={handleSubmitVinculo} className="card" style={{ background: "var(--bg-subtle)" }}>
              <div className="card-header" style={{ marginBottom: "0.75rem" }}>
                <h3 className="card-title" style={{ fontSize: "0.95rem" }}>
                  {editingVinculo ? `Editando Vínculo (${editingVinculo})` : "Novo Vínculo (MongoDB)"}
                </h3>
                {editingVinculo && (
                  <button type="button" className="btn btn-sm" onClick={resetVinculoForm}>
                    Cancelar
                  </button>
                )}
              </div>
              <div className="form-grid">
                <label className="form-field">
                  <span className="form-label">ID Vínculo * (PK)</span>
                  <input
                    className="form-input"
                    required
                    disabled={editingVinculo !== null}
                    placeholder="V-E103-CC"
                    value={vId}
                    onChange={(e) => setVId(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Estudante * (FK estudantes)</span>
                  <input
                    className="form-input"
                    required
                    list="nosql-est-mats"
                    placeholder="E101"
                    value={vEstMat}
                    onChange={(e) => setVEstMat(e.target.value)}
                  />
                  <datalist id="nosql-est-mats">
                    {estudantes.map((est) => (
                      <option key={est.matricula} value={est.matricula}>
                        CPF {est.usuario_cpf}
                      </option>
                    ))}
                  </datalist>
                </label>
                <label className="form-field">
                  <span className="form-label">Curso * (FK cursos)</span>
                  <input
                    className="form-input"
                    required
                    list="nosql-curso-cods"
                    placeholder="CC-VESP"
                    value={vCursoCod}
                    onChange={(e) => setVCursoCod(e.target.value)}
                  />
                  <datalist id="nosql-curso-cods">
                    {cursos.map((c) => (
                      <option key={c.codigo} value={c.codigo}>
                        {c.nome}
                      </option>
                    ))}
                  </datalist>
                </label>
                <label className="form-field">
                  <span className="form-label">Status * (Domínio Estrito)</span>
                  <select className="form-select" value={vStatus} onChange={(e) => setVStatus(e.target.value)}>
                    {(constraints?.domains.status_vinculo ?? ["Ativo", "Cancelada", "Formando", "Graduado"]).map((s) => (
                      <option key={s} value={s}>{s}</option>
                    ))}
                  </select>
                </label>
                <label className="form-field">
                  <span className="form-label">Data Entrada</span>
                  <input
                    type="date"
                    className="form-input"
                    value={vEntrada}
                    onChange={(e) => setVEntrada(e.target.value)}
                  />
                </label>
                <label className="form-field">
                  <span className="form-label">Data Saída</span>
                  <input
                    type="date"
                    className="form-input"
                    value={vSaida}
                    onChange={(e) => setVSaida(e.target.value)}
                  />
                </label>
              </div>
              <div style={{ marginTop: "0.9rem" }}>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  <Plus size={15} />
                  {editingVinculo ? "Salvar Alterações" : "Inserir Vínculo"}
                </button>
              </div>
            </form>

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID Vínculo</th>
                    <th>Estudante</th>
                    <th>Curso</th>
                    <th>Status</th>
                    <th>Entrada / Saída</th>
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {vinculos.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="empty-state">
                        Nenhum documento na coleção vinculos.
                      </td>
                    </tr>
                  ) : (
                    vinculos.map((v) => (
                      <tr
                        key={v.id_vinculo}
                        className={highlightKey === v.id_vinculo ? "row-highlight" : ""}
                      >
                        <td><code>{v.id_vinculo}</code></td>
                        <td><span className="badge badge-violet">{v.estudante_matricula}</span></td>
                        <td><span className="badge badge-blue">{v.curso_codigo}</span></td>
                        <td>
                          <span
                            className={`badge ${
                              v.status === "Ativo"
                                ? "badge-green"
                                : v.status === "Cancelada"
                                  ? "badge-rose"
                                  : "badge-amber"
                            }`}
                          >
                            {v.status}
                          </span>
                        </td>
                        <td>
                          {v.data_entrada || "—"} {v.data_saida ? `-> ${v.data_saida}` : ""}
                        </td>
                        <td style={{ whiteSpace: "nowrap" }}>
                          <button
                            type="button"
                            className="btn btn-sm"
                            style={{ marginRight: "0.35rem" }}
                            onClick={() => {
                              setEditingVinculo(v.id_vinculo);
                              setVId(v.id_vinculo);
                              setVEstMat(v.estudante_matricula);
                              setVCursoCod(v.curso_codigo);
                              setVEntrada(v.data_entrada || "");
                              setVStatus(v.status);
                              setVSaida(v.data_saida || "");
                            }}
                          >
                            <Pencil size={13} />
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-danger"
                            onClick={() => void handleDeleteVinculo(v.id_vinculo)}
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
      </div>

      <OperationLogCard entries={logs} title="Evidência em Tempo Real · MongoDB NoSQL" />
    </div>
  );
}
