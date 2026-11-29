import { useEffect, useState } from "react";
import { Badge, Button, Card, EmptyState, ErrorBanner } from "../components/ui";
import { api } from "../lib/api";
import { apiErrorMessage } from "../lib/apiError";
import { formatDateTime } from "../lib/format";
import type { Agent, AgentStatus, Operator } from "../types";

const STATUS_CYCLE: Record<AgentStatus, AgentStatus> = {
  stopped: "running",
  running: "paused",
  paused: "running",
  error: "stopped",
};

export function Agents() {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [operators, setOperators] = useState<Record<string, Operator>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [runningId, setRunningId] = useState<string | null>(null);
  const [lastRunNote, setLastRunNote] = useState<Record<string, string>>({});

  const load = () => {
    setLoading(true);
    Promise.all([api.get<Agent[]>("/agents"), api.get<Operator[]>("/operators")])
      .then(([agentsRes, operatorsRes]) => {
        setAgents(agentsRes.data);
        setOperators(Object.fromEntries(operatorsRes.data.map((o) => [o.id, o])));
      })
      .catch((err) => setError(apiErrorMessage(err)))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const toggleStatus = async (agent: Agent) => {
    try {
      await api.patch(`/agents/${agent.id}/status`, { status: STATUS_CYCLE[agent.status] });
      load();
    } catch (err) {
      setError(apiErrorMessage(err));
    }
  };

  const updateInterval = async (agent: Agent, poll_interval_seconds: number) => {
    try {
      await api.patch(`/agents/${agent.id}/configuration`, { poll_interval_seconds });
      load();
    } catch (err) {
      setError(apiErrorMessage(err));
    }
  };

  const updateMaxAge = async (agent: Agent, max_quote_age_seconds: number) => {
    try {
      await api.patch(`/agents/${agent.id}/configuration`, { max_quote_age_seconds });
      load();
    } catch (err) {
      setError(apiErrorMessage(err));
    }
  };

  const runNow = async (agent: Agent) => {
    setRunningId(agent.id);
    try {
      const res = await api.post(`/agents/${agent.id}/run`);
      setLastRunNote((prev) => ({
        ...prev,
        [agent.id]: res.data.success
          ? `${res.data.quotes_collected} cuotas recolectadas`
          : `Error: ${res.data.error}`,
      }));
      load();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setRunningId(null);
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold text-gray-100">Agentes</h1>
      <p className="text-sm text-gray-400">
        Cada operador tiene un agente recolector independiente. Si uno falla, los demás
        siguen funcionando.
      </p>

      <ErrorBanner message={error} />

      <Card>
        {loading ? (
          <p className="text-sm text-gray-500">Cargando...</p>
        ) : agents.length === 0 ? (
          <EmptyState>No hay agentes todavía — crea un operador primero.</EmptyState>
        ) : (
          <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-surface-border text-xs uppercase text-gray-500">
                <th className="py-2">Operador</th>
                <th>Estado</th>
                <th>Intervalo (s)</th>
                <th>Antigüedad máx. cuota (s)</th>
                <th>Último error</th>
                <th>Última ejecución</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {agents.map((agent) => (
                <tr key={agent.id} className="border-b border-surface-border/60">
                  <td className="py-2 font-medium text-gray-100">
                    {operators[agent.operator_id]?.name ?? agent.operator_id}
                  </td>
                  <td>
                    <Badge value={agent.status} />
                  </td>
                  <td>
                    <input
                      type="number"
                      min={1}
                      defaultValue={agent.configuration?.poll_interval_seconds ?? 60}
                      onBlur={(e) => updateInterval(agent, Number(e.target.value))}
                      className="w-20 rounded border border-surface-border bg-surface px-2 py-1 text-xs text-gray-200"
                    />
                    {agent.poll_interval_clamped && (
                      <div className="mt-1 text-xs text-amber-400">
                        Limitado a {agent.effective_poll_interval_seconds}s por el operador
                      </div>
                    )}
                  </td>
                  <td>
                    <input
                      type="number"
                      min={1}
                      defaultValue={agent.configuration?.max_quote_age_seconds ?? 30}
                      onBlur={(e) => updateMaxAge(agent, Number(e.target.value))}
                      className="w-20 rounded border border-surface-border bg-surface px-2 py-1 text-xs text-gray-200"
                    />
                  </td>
                  <td className="max-w-xs truncate text-xs text-gray-500" title={agent.last_error ?? ""}>
                    {agent.last_error ?? "—"}
                  </td>
                  <td className="text-xs text-gray-400">
                    {formatDateTime(agent.last_run_at)}
                    {lastRunNote[agent.id] && (
                      <div className="text-gray-500">{lastRunNote[agent.id]}</div>
                    )}
                  </td>
                  <td className="space-x-2 text-right whitespace-nowrap">
                    <Button
                      variant="secondary"
                      disabled={runningId === agent.id}
                      onClick={() => runNow(agent)}
                    >
                      {runningId === agent.id ? "Ejecutando..." : "Ejecutar ahora"}
                    </Button>
                    <Button variant="secondary" onClick={() => toggleStatus(agent)}>
                      {agent.status === "running" ? "Pausar" : "Activar"}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        )}
      </Card>
    </div>
  );
}
