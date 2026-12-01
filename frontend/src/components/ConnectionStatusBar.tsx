import { RefreshCw, ServerCrash, Wifi } from "lucide-react";
import type { DatabaseStatus, HealthResponse } from "../types/api";

interface ConnectionStatusBarProps {
  health: HealthResponse | null;
  loading: boolean;
  reconnecting: boolean;
  error: string | null;
  onRefresh: () => void;
  onReconnect: () => void;
}

function pillVariant(db: DatabaseStatus): "ok" | "fallback" | "down" {
  if (!db.connected) return "down";
  if (db.is_local_fallback) return "fallback";
  return "ok";
}

export function ConnectionStatusBar({
  health,
  loading,
  reconnecting,
  error,
  onRefresh,
  onReconnect,
}: ConnectionStatusBarProps) {
  const checkedTime = health?.checked_at
    ? new Date(health.checked_at).toLocaleTimeString("pt-BR")
    : "—";

  return (
    <section className="status-bar" aria-label="Status de conexão dos bancos">
      <div className="container status-bar-inner">
        <div className="status-pills">
          {health?.databases.map((db) => {
            const variant = pillVariant(db);
            return (
              <div
                key={db.key}
                className={`status-pill ${variant}`}
                title={
                  db.fallback_reason
                    ? `${db.mode} · Motivo: ${db.fallback_reason}`
                    : `${db.mode} · Banco: ${db.database}`
                }
              >
                <span className={`status-dot ${variant}`} aria-hidden="true" />
                <div className="status-pill-meta">
                  <span className="status-pill-title">
                    {db.label}{" "}
                    <span style={{ fontWeight: 400, color: "var(--text-muted)" }}>
                      ({db.database})
                    </span>
                  </span>
                  <span className="status-pill-sub">
                    {db.connected ? db.mode : "Desconectado"} · {db.latency_ms} ms
                  </span>
                </div>
              </div>
            );
          })}

          {!health && !error && (
            <div className="status-pill">
              <span className="status-pill-sub">
                Verificando conexões em tempo real...
              </span>
            </div>
          )}

          {error && (
            <div className="status-pill down">
              <ServerCrash size={15} />
              <span className="status-pill-sub">
                Backend indisponível: {error}
              </span>
            </div>
          )}
        </div>

        <div className="status-actions">
          <span>Atualizado: {checkedTime}</span>
          <button
            type="button"
            className="btn btn-sm"
            onClick={onRefresh}
            disabled={loading || reconnecting}
          >
            <RefreshCw size={13} className={loading ? "spin" : ""} />
            Atualizar
          </button>
          <button
            type="button"
            className="btn btn-sm"
            onClick={onReconnect}
            disabled={loading || reconnecting}
            title="Tentar reconexão com os bancos configurados no .env"
          >
            <Wifi size={13} />
            {reconnecting ? "Reconectando..." : "Reconectar"}
          </button>
        </div>
      </div>
    </section>
  );
}
