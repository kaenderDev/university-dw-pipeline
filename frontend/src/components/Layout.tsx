import type { ReactNode } from "react";
import { BarChart3, Database, FileJson2, Layers } from "lucide-react";
import type { AppTab, HealthResponse } from "../types/api";
import { ConnectionStatusBar } from "./ConnectionStatusBar";

interface LayoutProps {
  activeTab: AppTab;
  onTabChange: (tab: AppTab) => void;
  health: HealthResponse | null;
  healthLoading: boolean;
  reconnecting: boolean;
  healthError: string | null;
  onRefreshHealth: () => void;
  onReconnect: () => void;
  children: ReactNode;
}

const TABS: Array<{
  id: AppTab;
  label: string;
  badge: string;
  icon: typeof Database;
}> = [
  {
    id: "relational",
    label: "CRUD Relacional",
    badge: "Parte 1 · SQL",
    icon: Database,
  },
  {
    id: "nosql",
    label: "CRUD NoSQL",
    badge: "Parte 2 · MongoDB",
    icon: FileJson2,
  },
  {
    id: "analytics",
    label: "Analytics DW",
    badge: "Parte 3 · Hop",
    icon: BarChart3,
  },
];

export function Layout({
  activeTab,
  onTabChange,
  health,
  healthLoading,
  reconnecting,
  healthError,
  onRefreshHealth,
  onReconnect,
  children,
}: LayoutProps) {
  return (
    <div className="app-shell">
      <header className="top-header">
        <div className="container header-inner">
          <div className="brand-row">
            <div className="brand-title-group">
              <div className="brand-badge" aria-hidden="true">
                <Layers size={20} />
              </div>
              <div>
                <h1 className="brand-title">
                  Sistema Integrado de Engenharia de Dados
                </h1>
                <p className="brand-subtitle">
                  PostgreSQL Operacional · MongoDB NoSQL · Data Warehouse Esquema Estrela
                </p>
              </div>
            </div>

            <nav className="nav-tabs" aria-label="Navegação principal">
              {TABS.map((tab) => {
                const Icon = tab.icon;
                const isActive = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    className={`nav-tab ${isActive ? "active" : ""}`}
                    onClick={() => onTabChange(tab.id)}
                  >
                    <Icon size={16} />
                    <span>{tab.label}</span>
                    <span className="nav-tab-badge">{tab.badge}</span>
                  </button>
                );
              })}
            </nav>
          </div>
        </div>
      </header>

      <ConnectionStatusBar
        health={health}
        loading={healthLoading}
        reconnecting={reconnecting}
        error={healthError}
        onRefresh={onRefreshHealth}
        onReconnect={onReconnect}
      />

      <main className="main-content">
        <div className="container">{children}</div>
      </main>
    </div>
  );
}
