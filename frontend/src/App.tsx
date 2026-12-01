import { useCallback, useEffect, useState } from "react";
import { AnalyticsDwView } from "./components/AnalyticsDwView";
import { Layout } from "./components/Layout";
import { NoSqlCrudView } from "./components/NoSqlCrudView";
import { RelationalCrudView } from "./components/RelationalCrudView";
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
      {activeTab === "relational" && <RelationalCrudView />}

      {activeTab === "nosql" && <NoSqlCrudView />}

      {activeTab === "analytics" && <AnalyticsDwView />}
    </Layout>
  );
}

export default App;
