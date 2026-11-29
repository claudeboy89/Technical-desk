import { useEffect, useState } from "react";
import { Button, Card, ErrorBanner } from "../components/ui";
import { api } from "../lib/api";
import { apiErrorMessage } from "../lib/apiError";
import type { RuntimeConfig } from "../types";

export function Settings() {
  const [config, setConfig] = useState<RuntimeConfig | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);

  const load = () => {
    api
      .get<RuntimeConfig>("/config")
      .then((res) => setConfig(res.data))
      .catch((err) => setError(apiErrorMessage(err)));
  };

  useEffect(load, []);

  const save = async () => {
    if (!config) return;
    setSaving(true);
    setError(null);
    setSaved(false);
    try {
      const res = await api.put<RuntimeConfig>("/config", {
        scanner_enabled: config.scanner_enabled,
        prematch_scan_interval_seconds: config.prematch_scan_interval_seconds,
        live_scan_interval_seconds: config.live_scan_interval_seconds,
        min_roi_percent: config.min_roi_percent,
        default_stake_cop: config.default_stake_cop,
      });
      setConfig(res.data);
      setSaved(true);
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (!config) {
    return (
      <div className="space-y-6">
        <h1 className="text-xl font-semibold text-gray-100">Configuración</h1>
        <ErrorBanner message={error} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold text-gray-100">Configuración</h1>
      <ErrorBanner message={error} />

      <Card title="Scanner">
        <div className="space-y-4">
          <label className="flex items-center gap-3 text-sm text-gray-200">
            <input
              type="checkbox"
              checked={config.scanner_enabled}
              onChange={(e) => setConfig({ ...config, scanner_enabled: e.target.checked })}
              className="h-4 w-4"
            />
            Scanner encendido
          </label>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs text-gray-400">
                Intervalo prepartido (segundos)
              </label>
              <input
                type="number"
                min={5}
                value={config.prematch_scan_interval_seconds}
                onChange={(e) =>
                  setConfig({ ...config, prematch_scan_interval_seconds: Number(e.target.value) })
                }
                className="w-full rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-gray-400">
                Intervalo en vivo (segundos)
              </label>
              <input
                type="number"
                min={5}
                value={config.live_scan_interval_seconds}
                onChange={(e) =>
                  setConfig({ ...config, live_scan_interval_seconds: Number(e.target.value) })
                }
                className="w-full rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-gray-400">ROI mínimo (%)</label>
              <input
                type="number"
                step="0.1"
                min={0}
                max={999.999}
                value={config.min_roi_percent}
                onChange={(e) => setConfig({ ...config, min_roi_percent: Number(e.target.value) })}
                className="w-full rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-gray-400">
                Monto de apuesta por defecto (COP)
              </label>
              <input
                type="number"
                min={1}
                value={config.default_stake_cop}
                onChange={(e) =>
                  setConfig({ ...config, default_stake_cop: Number(e.target.value) })
                }
                className="w-full rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
              />
              <p className="mt-1 text-xs text-gray-500">
                Valor que aparece pre-llenado al ejecutar una oportunidad; se puede cambiar por
                oportunidad antes de ejecutar.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <Button onClick={save} disabled={saving}>
              {saving ? "Guardando..." : "Guardar cambios"}
            </Button>
            {saved && <span className="text-xs text-emerald-400">Guardado.</span>}
          </div>
        </div>
      </Card>

      <Card title="Ejecución real">
        <p className="text-sm text-gray-300">
          Estado:{" "}
          <span className={config.real_execution_enabled ? "text-red-400" : "text-emerald-400"}>
            {config.real_execution_enabled ? "HABILITADA" : "deshabilitada (simulador)"}
          </span>
        </p>
        <p className="mt-2 text-xs text-gray-500">
          Se activa con la variable de entorno <code>REAL_EXECUTION_ENABLED</code> del backend,
          no desde aquí — permanecerá deshabilitada hasta validar permisos y seguridad por
          operador (Fase 7).
        </p>
      </Card>
    </div>
  );
}
