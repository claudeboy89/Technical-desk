import { useEffect, useState } from "react";
import { Badge, Card, EmptyState, ErrorBanner } from "../components/ui";
import { api } from "../lib/api";
import { apiErrorMessage } from "../lib/apiError";
import { formatCOP } from "../lib/format";
import type { Agent, Bankroll, Operator, Surebet } from "../types";

export function Dashboard() {
  const [apiStatus, setApiStatus] = useState<"checking" | "ok" | "down">("checking");
  const [operators, setOperators] = useState<Operator[]>([]);
  const [agentByOperatorId, setAgentByOperatorId] = useState<Record<string, Agent>>({});
  const [bankroll, setBankroll] = useState<Bankroll | null>(null);
  const [prematchCount, setPrematchCount] = useState(0);
  const [liveCount, setLiveCount] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get("/health")
      .then(() => setApiStatus("ok"))
      .catch(() => setApiStatus("down"));

    api.get<Operator[]>("/operators").then((res) => setOperators(res.data));
    // The operator's own `status` field is never updated once an agent
    // starts/stops collecting (only Agent.status is — see app/services/scanner.py),
    // so whether an operator is actually scanning is read from its agent,
    // the same way the Agents page does, not from Operator.status.
    api
      .get<Agent[]>("/agents")
      .then((res) => setAgentByOperatorId(Object.fromEntries(res.data.map((a) => [a.operator_id, a]))));
    api.get<Bankroll>("/bankroll").then((res) => setBankroll(res.data));
    api
      .get<Surebet[]>("/opportunities/prematch")
      .then((res) => setPrematchCount(res.data.length))
      .catch(() => undefined);
    api
      .get<Surebet[]>("/opportunities/live")
      .then((res) => setLiveCount(res.data.length))
      .catch((err) => setError(apiErrorMessage(err)));
  }, []);

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-surface-border bg-surface-raised p-6">
        <h1 className="text-xl font-semibold text-gray-100">Dashboard</h1>
        <p className="mt-2 text-sm text-gray-400">
          Estado de la API:{" "}
          <span
            className={
              apiStatus === "ok"
                ? "text-emerald-400"
                : apiStatus === "down"
                  ? "text-red-400"
                  : "text-gray-400"
            }
          >
            {apiStatus === "checking" ? "verificando..." : apiStatus}
          </span>
        </p>
      </div>

      <ErrorBanner message={error} />

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <div className="text-xs uppercase text-gray-500">Capital disponible</div>
          <div className="mt-1 text-2xl font-semibold text-emerald-400">
            {bankroll ? formatCOP(bankroll.available_capital) : "—"}
          </div>
        </Card>
        <Card>
          <div className="text-xs uppercase text-gray-500">Oportunidades prepartido</div>
          <div className="mt-1 text-2xl font-semibold text-gray-100">{prematchCount}</div>
        </Card>
        <Card>
          <div className="text-xs uppercase text-gray-500">Oportunidades en vivo</div>
          <div className="mt-1 text-2xl font-semibold text-gray-100">{liveCount}</div>
        </Card>
      </div>

      <Card title="Operadores">
        {operators.length === 0 ? (
          <EmptyState>No hay operadores disponibles aún.</EmptyState>
        ) : (
          <ul className="divide-y divide-surface-border">
            {operators.map((op) => (
              <li key={op.id} className="flex items-center justify-between py-2 text-sm">
                <span className="text-gray-100">{op.name}</span>
                <Badge value={agentByOperatorId[op.id]?.status ?? "stopped"} />
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
