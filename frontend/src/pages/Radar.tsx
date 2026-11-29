import { useState } from "react";
import { Button, Card, EmptyState, ErrorBanner } from "../components/ui";
import { api } from "../lib/api";
import { apiErrorMessage } from "../lib/apiError";
import { formatDateTime, formatPercent } from "../lib/format";
import type { RadarAlert } from "../types";

const DEFAULT_BOOKMAKERS = ["betsson", "unibet_uk", "coral", "ladbrokes_uk"];

export function Radar() {
  const [sportKey, setSportKey] = useState("soccer_epl");
  const [alerts, setAlerts] = useState<RadarAlert[]>([]);
  const [eventsChecked, setEventsChecked] = useState<number | null>(null);
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const scan = async () => {
    setScanning(true);
    setError(null);
    try {
      const res = await api.post("/radar/scan", {
        sport_key: sportKey,
        bookmakers: DEFAULT_BOOKMAKERS,
      });
      setAlerts(res.data.alerts_found);
      setEventsChecked(res.data.events_checked);
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setScanning(false);
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold text-gray-100">Radar (experimental)</h1>

      <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-4 text-sm text-amber-200">
        <p className="font-semibold">Esto NO son cuotas operables de ninguna casa colombiana.</p>
        <p className="mt-1 text-amber-200/80">
          El radar compara cuotas reales de casas <strong>internacionales</strong> (Betsson,
          Unibet, Coral, Ladbrokes vía The Odds API) que podrían compartir proveedor de
          plataforma con algunas casas colombianas. Es solo una pista para que{" "}
          <strong>verifiques manualmente</strong> la cuota real en la casa colombiana antes de
          apostar. No hay botón de ejecutar aquí a propósito — esta página nunca se conecta con
          el motor de ejecución ni con tu capital.
        </p>
      </div>

      <Card>
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="mb-1 block text-xs text-gray-400">
              Deporte/liga (sport_key de The Odds API)
            </label>
            <input
              value={sportKey}
              onChange={(e) => setSportKey(e.target.value)}
              placeholder="soccer_epl"
              className="w-64 rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
            />
          </div>
          <Button onClick={scan} disabled={scanning}>
            {scanning ? "Escaneando..." : "Escanear ahora"}
          </Button>
        </div>
        <p className="mt-2 text-xs text-gray-500">
          Ejemplos: soccer_epl, soccer_spain_la_liga, soccer_uefa_champs_league,
          basketball_euroleague. No corre automáticamente — cada escaneo consume tu cuota
          mensual de The Odds API.
        </p>
      </Card>

      <ErrorBanner message={error} />

      <Card title="Divergencias detectadas">
        {eventsChecked !== null && (
          <p className="mb-3 text-xs text-gray-500">
            {eventsChecked} eventos revisados en el último escaneo.
          </p>
        )}
        {alerts.length === 0 ? (
          <EmptyState>
            {eventsChecked === null
              ? "Corre un escaneo para buscar divergencias."
              : "No se encontró ninguna divergencia en este escaneo."}
          </EmptyState>
        ) : (
          <div className="space-y-3">
            {alerts.map((alert) => (
              <div
                key={alert.id}
                className="rounded-md border border-amber-500/30 bg-surface p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-sm font-medium text-gray-100">
                      {alert.home_team} vs {alert.away_team}
                    </div>
                    <div className="text-xs text-gray-500">
                      {alert.competition} · Detectada {formatDateTime(alert.detected_at)}
                    </div>
                  </div>
                  <div className="text-lg font-semibold text-amber-400">
                    {formatPercent(alert.roi_percent)} ROI (proxy)
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  {alert.legs.map((leg, i) => (
                    <span
                      key={i}
                      className="rounded bg-surface-border/60 px-2 py-1 text-xs text-gray-200"
                    >
                      {leg.bookmaker} · {leg.selection} @ {leg.odds}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
