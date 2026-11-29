import { AlertTriangle, CheckCircle2, ShieldAlert, X, XCircle } from "lucide-react";
import type { FeedbackNotice } from "../types/api";

interface AlertBannerProps {
  notice: FeedbackNotice | null;
  onDismiss: () => void;
}

export function AlertBanner({ notice, onDismiss }: AlertBannerProps) {
  if (!notice) return null;

  const Icon =
    notice.kind === "success"
      ? CheckCircle2
      : notice.kind === "integrity"
        ? ShieldAlert
        : notice.kind === "domain"
          ? AlertTriangle
          : XCircle;

  const badgeLabel =
    notice.kind === "success"
      ? "Operação Confirmada"
      : notice.kind === "integrity"
        ? "Integridade Referencial / Chave"
        : notice.kind === "domain"
          ? "Regra de Domínio / Not Null"
          : "Erro";

  return (
    <div
      className={`alert-box ${notice.kind}`}
      role={notice.kind === "success" ? "status" : "alert"}
    >
      <div style={{ display: "flex", gap: "0.75rem", alignItems: "flex-start" }}>
        <Icon size={20} style={{ flexShrink: 0, marginTop: "2px" }} />
        <div>
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              gap: "0.5rem",
              marginBottom: "0.2rem",
            }}
          >
            <strong>{notice.title}</strong>
            <span className="badge badge-amber" style={{ background: "rgba(255,255,255,0.7)", color: "inherit", borderColor: "currentColor" }}>
              {badgeLabel}
            </span>
            {notice.field && (
              <span className="badge badge-blue" style={{ background: "rgba(255,255,255,0.75)" }}>
                Campo: {notice.field}
              </span>
            )}
            <span style={{ fontSize: "0.75rem", opacity: 0.75 }}>
              {notice.timestamp}
            </span>
          </div>

          <p style={{ margin: "0.15rem 0", fontSize: "0.88rem" }}>{notice.message}</p>

          {(notice.constraint || notice.suggestion) && (
            <div style={{ marginTop: "0.4rem", fontSize: "0.8rem", opacity: 0.9 }}>
              {notice.constraint && (
                <div>
                  <strong>Restrição:</strong> {notice.constraint}
                </div>
              )}
              {notice.suggestion && (
                <div>
                  <strong>Como resolver:</strong> {notice.suggestion}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      <button
        type="button"
        className="btn btn-sm"
        onClick={onDismiss}
        aria-label="Fechar alerta"
        style={{ flexShrink: 0, background: "rgba(255,255,255,0.75)" }}
      >
        <X size={14} />
      </button>
    </div>
  );
}
