import { useCallback, useEffect, useState } from "react";
import { Layout } from "./components/Layout";
import { fetchHealth, reconnectDatabases } from "./services/api";
import type { AppTab, HealthResponse } from "./types/api";

export function App() {
  const [activeTab, setActiveTab] = useState<AppTab>("relational");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthLoading, setHealthLoading] = useState<boolean>(true);
  const [reconnecting, setReconnecting] = useState<boolean>(false);
  const [healthError, setHealthError] = useState<string | null>(null);

  const loadHealth = useCallback(async () => {
    setHealthLoading(true);
    try {
      const data = await fetchHealth();
      setHealth(data);
      setHealthError(null);
    } catch (err) {
      setHealthError(
        err instanceof Error ? err.message : "Falha ao consultar /api/health"
      );
    } finally {
      setHealthLoading(false);
    }
  }, []);

  const handleReconnect = useCallback(async () => {
    setReconnecting(true);
    try {
      const data = await reconnectDatabases();
      setHealth(data);
      setHealthError(null);
    } catch (err) {
      setHealthError(
        err instanceof Error ? err.message : "Falha ao reconectar bancos"
      );
    } finally {
      setReconnecting(false);
    }
  }, []);

  useEffect(() => {
    void loadHealth();
    const timer = window.setInterval(() => {
      void loadHealth();
    }, 10000);
    return () => window.clearInterval(timer);
  }, [loadHealth]);

  return (
    <Layout
      activeTab={activeTab}
      onTabChange={setActiveTab}
      health={health}
      healthLoading={healthLoading}
      reconnecting={reconnecting}
      healthError={healthError}
      onRefreshHealth={loadHealth}
      onReconnect={handleReconnect}
    >
      {activeTab === "relational" && (
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Parte 1 · CRUD Relacional (PostgreSQL)</h2>
              <p className="card-subtitle">
                Gerenciamento das entidades usuario, professor, turma e leciona via SQLService.
              </p>
            </div>
            <span className="badge badge-blue">Estrutura UI pronta</span>
          </div>
          <p className="empty-state">
            Módulo de formulários e tabelas em preparação na próxima entrega.
          </p>
        </section>
      )}

      {activeTab === "nosql" && (
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Parte 2 · CRUD NoSQL (MongoDB)</h2>
              <p className="card-subtitle">
                Coleções usuario, estudante, curso e vinculo com validação de domínio e integridade referencial.
              </p>
            </div>
            <span className="badge badge-violet">Estrutura UI pronta</span>
          </div>
          <p className="empty-state">
            Módulo de formulários e alertas de integridade em preparação na próxima entrega.
          </p>
        </section>
      )}

      {activeTab === "analytics" && (
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Parte 3 · Analytics Data Warehouse</h2>
              <p className="card-subtitle">
                Consultas ao Esquema Estrela (fato_turma + dimensões) populado pelo Apache Hop.
              </p>
            </div>
            <span className="badge badge-green">Estrutura UI pronta</span>
          </div>
          <p className="empty-state">
            Painel de gráficos e filtros 2020–2026 em preparação.
          </p>
        </section>
      )}
    </Layout>
  );
}

export default App;
