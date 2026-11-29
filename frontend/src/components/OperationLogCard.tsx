import { History } from "lucide-react";
import type { OperationLogEntry } from "../types/api";

interface OperationLogCardProps {
  entries: OperationLogEntry[];
  title?: string;
}

const BADGE_CLASS: Record<OperationLogEntry["operation"], string> = {
  CREATE: "badge-green",
  UPDATE: "badge-blue",
  DELETE: "badge-rose",
  ERROR: "badge-amber",
};

export function OperationLogCard({
  entries,
  title = "Evidência em Tempo Real (Últimas Operações)",
}: OperationLogCardProps) {
  return (
    <section className="card" style={{ marginTop: "1rem" }}>
      <div className="card-header" style={{ marginBottom: "0.65rem" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <History size={17} />
          <h3 className="card-title" style={{ fontSize: "0.95rem" }}>
            {title}
          </h3>
        </div>
        <span style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
          Atualização imediata pós-operação
        </span>
      </div>

      {entries.length === 0 ? (
        <p style={{ margin: 0, fontSize: "0.84rem", color: "var(--text-muted)" }}>
          Execute uma criação, edição ou remoção para visualizar o histórico imediato de operações no banco.
        </p>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.45rem" }}>
          {entries.map((entry) => (
            <div
              key={entry.id}
              style={{
                display: "flex",
                flexWrap: "wrap",
                alignItems: "center",
                justifyContent: "space-between",
                gap: "0.5rem",
                padding: "0.45rem 0.7rem",
                borderRadius: "8px",
                background: "var(--bg-subtle)",
                border: "1px solid var(--border-color)",
                fontSize: "0.82rem",
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <span className={`badge ${BADGE_CLASS[entry.operation]}`}>
                  {entry.operation}
                </span>
                <strong>{entry.entity}</strong>
                <span>{entry.summary}</span>
              </div>
              <span style={{ color: "var(--text-muted)", fontSize: "0.76rem" }}>
                {entry.timestamp}
              </span>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
