import { useEffect, useState } from "react";
import { Button, Card, ErrorBanner } from "../components/ui";
import { api } from "../lib/api";
import { apiErrorMessage } from "../lib/apiError";
import type { Agent, RuntimeConfig, Surebet } from "../types";

export function Scanner() {
  const [config, setConfig] = useState<RuntimeConfig | null>(null);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [prematchCount, setPrematchCount] = useState(0);
  const [liveCount, setLiveCount] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [toggling, setToggling] = useState(false);

  const load = () => {
    Promise.all([
      api.get<RuntimeConfig>("/config"),
      api.get<Agent[]>("/agents"),
      api.get<Surebet[]>("/opportunities/prematch"),
      api.get<Surebet[]>("/opportunities/live"),
    ])
      .then(([configRes, agentsRes, prematchRes, liveRes]) => {
        setConfig(configRes.data);
        setAgents(agentsRes.data);
        setPrematchCount(prematchRes.data.length);
        setLiveCount(liveRes.data.length);
      })
      .catch((err) => setError(apiErrorMessage(err)));
  };

  useEffect(load, []);

  const toggleScanner = async () => {
    if (!config) return;
    setToggling(true);
    try {
      const res = await api.put<RuntimeConfig>("/config", {
        scanner_enabled: !config.scanner_enabled,
      });
      setConfig(res.data);
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setToggling(false);
    }
  };

  const runningAgents = agents.filter((a) => a.status === "running").length;

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold text-gray-100">Scanner</h1>
      <ErrorBanner message={error} />

      <Card title="Estado general">
        <div className="flex items-center justify-between">
          <div>
            <div className="text-sm text-gray-400">Scanner</div>
            <div
              className={`text-lg font-semibold ${config?.scanner_enabled ? "text-emerald-400" : "text-gray-400"}`}
            >
              {config?.scanner_enabled ? "Encendido" : "Apagado"}
            </div>
          </div>
          <Button onClick={toggleScanner} disabled={!config || toggling}>
            {config?.scanner_enabled ? "Apagar" : "Encender"}
          </Button>
        </div>
      </Card>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <div className="text-xs uppercase text-gray-500">Agentes activos</div>
          <div className="mt-1 text-2xl font-semibold text-gray-100">
            {runningAgents} / {agents.length}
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

      <p className="text-xs text-gray-500">
        Los agentes recolectores reales por operador (consulta periódica de cuotas) se
        implementan en la Fase 6 — hoy este panel refleja la configuración y los datos que ya
        existan en el sistema.
      </p>
    </div>
  );
}
