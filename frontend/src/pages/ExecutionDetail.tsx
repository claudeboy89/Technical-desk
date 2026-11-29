import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Badge, Button, Card, ErrorBanner } from "../components/ui";
import { api } from "../lib/api";
import { apiErrorMessage } from "../lib/apiError";
import { formatCOP, formatDateTime, formatPercent } from "../lib/format";
import type {
  CoverageAlternative,
  Execution,
  ExecutionReconcileResult,
  Exposure,
} from "../types";

const ACTIONS: Record<string, { label: string; action: string }[]> = {
  selected: [{ label: "Validar", action: "validate" }],
  validating: [{ label: "Preparar", action: "prepare" }],
  prepared: [
    { label: "Autorizar", action: "authorize" },
    { label: "Cancelar", action: "cancel" },
  ],
  authorized: [
    { label: "Enviar", action: "submit" },
    { label: "Cancelar", action: "cancel" },
  ],
  submitting: [{ label: "Reconciliar", action: "reconcile" }],
  partial: [
    { label: "Reconciliar", action: "reconcile" },
    { label: "Cerrar con exposición", action: "close-with-exposure" },
  ],
};

export function ExecutionDetail() {
  const { id } = useParams<{ id: string }>();
  const [execution, setExecution] = useState<Execution | null>(null);
  const [exposure, setExposure] = useState<Exposure | null>(null);
  const [alternatives, setAlternatives] = useState<CoverageAlternative[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);

  const load = () => {
    if (!id) return;
    api.get<Execution>(`/executions/${id}`).then((res) => {
      setExecution(res.data);
      if (res.data.status === "partial") {
        api.get<Exposure>(`/executions/${id}/exposure`).then((r) => setExposure(r.data));
        api
          .get<CoverageAlternative[]>(`/executions/${id}/coverage-alternatives`)
          .then((r) => setAlternatives(r.data));
      } else {
        setExposure(null);
        setAlternatives([]);
      }
    });
  };

  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(load, [id]);

  const runAction = async (action: string) => {
    if (!id) return;
    setBusyAction(action);
    setError(null);
    try {
      if (action === "reconcile") {
        const res = await api.post<ExecutionReconcileResult>(`/executions/${id}/reconcile`);
        setExecution(res.data.execution);
        setExposure(res.data.exposure);
        setAlternatives(res.data.coverage_alternatives);
      } else {
        const res = await api.post<Execution>(`/executions/${id}/${action}`);
        setExecution(res.data);
        if (res.data.status !== "partial") {
          setExposure(null);
          setAlternatives([]);
        }
      }
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setBusyAction(null);
    }
  };

  if (!execution) {
    return (
      <div className="space-y-6">
        <ErrorBanner message={error} />
        <p className="text-sm text-gray-500">Cargando ejecución...</p>
      </div>
    );
  }

  const actions = ACTIONS[execution.status] ?? [];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-gray-100">Ejecución</h1>
          <p className="text-xs text-gray-500">{execution.id}</p>
        </div>
        <Badge value={execution.status} />
      </div>

      <ErrorBanner message={error} />
      <ErrorBanner message={execution.last_error} />

      <Card title="Resumen">
        <div className="grid grid-cols-2 gap-4 text-sm md:grid-cols-4">
          <div>
            <div className="text-xs text-gray-500">Capital solicitado</div>
            <div className="text-gray-100">{formatCOP(execution.requested_capital)}</div>
          </div>
          <div>
            <div className="text-xs text-gray-500">ROI revalidado</div>
            <div className="text-gray-100">
              {execution.revalidated_roi_percent ? formatPercent(execution.revalidated_roi_percent) : "—"}
            </div>
          </div>
          <div>
            <div className="text-xs text-gray-500">Beneficio estimado</div>
            <div className="text-gray-100">
              {execution.expected_profit ? formatCOP(execution.expected_profit) : "—"}
            </div>
          </div>
          <div>
            <div className="text-xs text-gray-500">Autorizada</div>
            <div className="text-gray-100">{formatDateTime(execution.authorized_at)}</div>
          </div>
        </div>

        {actions.length > 0 && (
          <div className="mt-4 flex gap-2">
            {actions.map((a) => (
              <Button
                key={a.action}
                variant={a.action === "cancel" ? "danger" : "primary"}
                disabled={busyAction !== null}
                onClick={() => runAction(a.action)}
              >
                {busyAction === a.action ? "Procesando..." : a.label}
              </Button>
            ))}
          </div>
        )}
      </Card>

      {exposure && (
        <Card title="Exposición (sección 9)" className="border-orange-500/40">
          <div className="grid grid-cols-2 gap-4 text-sm md:grid-cols-4">
            <div>
              <div className="text-xs text-gray-500">Cubierto</div>
              <div className="text-emerald-400">{exposure.accepted_selections.join(", ") || "—"}</div>
            </div>
            <div>
              <div className="text-xs text-gray-500">Sin cobertura</div>
              <div className="text-red-400">{exposure.uncovered_selections.join(", ") || "—"}</div>
            </div>
            <div>
              <div className="text-xs text-gray-500">Capital comprometido</div>
              <div className="text-gray-100">{formatCOP(exposure.committed_capital)}</div>
            </div>
            <div>
              <div className="text-xs text-gray-500">En riesgo (peor caso)</div>
              <div className="text-red-400">{formatCOP(exposure.at_risk_amount)}</div>
            </div>
          </div>

          {alternatives.length > 0 && (
            <div className="mt-4">
              <div className="mb-2 text-xs uppercase text-gray-500">
                Alternativas de cobertura disponibles (requieren nueva autorización manual)
              </div>
              <div className="flex flex-wrap gap-2">
                {alternatives.map((alt, i) => (
                  <span key={i} className="rounded bg-surface-border/60 px-2 py-1 text-xs text-gray-200">
                    {alt.operator_slug} · {alt.selection} @ {alt.odds}
                  </span>
                ))}
              </div>
            </div>
          )}
        </Card>
      )}

      <Card title="Patas">
        <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-surface-border text-xs uppercase text-gray-500">
              <th className="py-2">Selección</th>
              <th>Cuota solicitada</th>
              <th>Stake solicitado</th>
              <th>Cuota aceptada</th>
              <th>Stake aceptado</th>
              <th>Estado</th>
              <th>Id operador</th>
            </tr>
          </thead>
          <tbody>
            {execution.legs.map((leg) => (
              <tr key={leg.id} className="border-b border-surface-border/60">
                <td className="py-2 text-gray-100">{leg.selection}</td>
                <td className="text-gray-300">{leg.requested_odds}</td>
                <td className="text-gray-300">{formatCOP(leg.requested_stake)}</td>
                <td className="text-gray-300">{leg.accepted_odds ?? "—"}</td>
                <td className="text-gray-300">
                  {leg.accepted_stake ? formatCOP(leg.accepted_stake) : "—"}
                </td>
                <td>
                  <Badge value={leg.status} />
                </td>
                <td className="text-xs text-gray-500">{leg.operator_bet_id ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
        {execution.legs.some((l) => l.error_message) && (
          <div className="mt-3 space-y-1">
            {execution.legs
              .filter((l) => l.error_message)
              .map((l) => (
                <p key={l.id} className="text-xs text-red-400">
                  {l.selection}: {l.error_message}
                </p>
              ))}
          </div>
        )}
      </Card>

      {execution.status === "completed" && (
        <p className="text-xs text-gray-500">
          La liquidación del resultado real (ganada/perdida) aún no está disponible desde la
          interfaz — requiere un feed de resultados en vivo, pendiente de una fase posterior.
        </p>
      )}
    </div>
  );
}
