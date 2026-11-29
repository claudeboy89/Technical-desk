import { useEffect, useState } from "react";
import { Button, Card, ErrorBanner } from "../components/ui";
import { api } from "../lib/api";
import { apiErrorMessage } from "../lib/apiError";
import type { Agent, RuntimeConfig, Surebet } from "../types";

interface TickSummary {
  agents_run: number;
  quotes_collected: number;
  agents_failed: number;
  surebets_active: number;
}

export function Scanner() {
  const [config, setConfig] = useState<RuntimeConfig | null>(null);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [prematchCount, setPrematchCount] = useState(0);
  const [liveCount, setLiveCount] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [toggling, setToggling] = useState(false);
  const [ticking, setTicking] = useState(false);
  const [lastTick, setLastTick] = useState<TickSummary | null>(null);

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

  const runTick = async () => {
    setTicking(true);
    setError(null);
    try {
      const res = await api.post<TickSummary>("/scanner/tick");
      setLastTick(res.data);
      load();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setTicking(false);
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
          <div className="flex items-center gap-2">
            <Button variant="secondary" onClick={runTick} disabled={ticking}>
              {ticking ? "Ejecutando..." : "Ejecutar ciclo ahora"}
            </Button>
            <Button onClick={toggleScanner} disabled={!config || toggling}>
              {config?.scanner_enabled ? "Apagar" : "Encender"}
            </Button>
          </div>
        </div>
        {lastTick && (
          <p className="mt-3 text-xs text-gray-400">
            Último ciclo: {lastTick.agents_run} agentes ejecutados, {lastTick.quotes_collected}{" "}
            cuotas recolectadas, {lastTick.agents_failed} fallidos, {lastTick.surebets_active}{" "}
            oportunidades activas.
          </p>
        )}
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
        Cada agente recolecta cuotas de forma independiente según su propio intervalo (ver
        Agentes). En este contenedor de desarrollo no hay un worker Celery corriendo en segundo
        plano, así que el ciclo automático no avanza solo — usa "Ejecutar ahora" en Agentes para
        forzar una recolección puntual. En producción (`celery -A app.workers.celery_app beat`
        + `worker`), esto ocurre solo cada pocos segundos mientras el scanner esté encendido.
      </p>
    </div>
  );
}
