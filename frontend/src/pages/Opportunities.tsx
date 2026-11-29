import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Button, Card, EmptyState, ErrorBanner } from "../components/ui";
import { api } from "../lib/api";
import { apiErrorMessage } from "../lib/apiError";
import { formatDateTime, formatPercent } from "../lib/format";
import type { MatchPhase, Operator, RuntimeConfig, Surebet } from "../types";

export function Opportunities({ phase }: { phase: MatchPhase }) {
  const navigate = useNavigate();
  const [opportunities, setOpportunities] = useState<Surebet[]>([]);
  const [operators, setOperators] = useState<Record<string, Operator>>({});
  const [defaultStake, setDefaultStake] = useState("1000000");
  const [minRoi, setMinRoi] = useState("");
  const [sportSlug, setSportSlug] = useState("");
  const [capitalByOpportunity, setCapitalByOpportunity] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [executingId, setExecutingId] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    const params: Record<string, string> = {};
    if (minRoi) params.min_roi_percent = minRoi;
    if (sportSlug) params.sport_slug = sportSlug;

    Promise.all([
      api.get<Surebet[]>(`/opportunities/${phase}`, { params }),
      api.get<Operator[]>("/operators"),
      api.get<RuntimeConfig>("/config"),
    ])
      .then(([oppsRes, opsRes, configRes]) => {
        setOpportunities(oppsRes.data);
        setOperators(Object.fromEntries(opsRes.data.map((o) => [o.id, o])));
        setDefaultStake(String(configRes.data.default_stake_cop));
      })
      .catch((err) => setError(apiErrorMessage(err)))
      .finally(() => setLoading(false));
  };

  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(load, [phase]);

  const title = phase === "prematch" ? "Oportunidades prepartido" : "Oportunidades en vivo";

  const execute = async (surebet: Surebet) => {
    const capital = capitalByOpportunity[surebet.id] || defaultStake;
    setExecutingId(surebet.id);
    setError(null);
    try {
      const res = await api.post("/executions", { surebet_id: surebet.id, capital });
      navigate(`/execution/${res.data.id}`);
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setExecutingId(null);
    }
  };

  const operatorName = useMemo(
    () => (id: string) => operators[id]?.name ?? id.slice(0, 8),
    [operators],
  );

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold text-gray-100">{title}</h1>
      <ErrorBanner message={error} />

      <Card>
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="mb-1 block text-xs text-gray-400">Deporte</label>
            <input
              value={sportSlug}
              onChange={(e) => setSportSlug(e.target.value)}
              placeholder="football"
              className="rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-gray-400">ROI mínimo (%)</label>
            <input
              type="number"
              step="0.1"
              value={minRoi}
              onChange={(e) => setMinRoi(e.target.value)}
              className="w-28 rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
            />
          </div>
          <Button variant="secondary" onClick={load}>
            Filtrar
          </Button>
        </div>
      </Card>

      <Card>
        {loading ? (
          <p className="text-sm text-gray-500">Cargando...</p>
        ) : opportunities.length === 0 ? (
          <EmptyState>
            No hay oportunidades {phase === "prematch" ? "prepartido" : "en vivo"} detectadas con
            estos filtros.
          </EmptyState>
        ) : (
          <div className="space-y-3">
            {opportunities.map((opp) => (
              <div
                key={opp.id}
                className="rounded-md border border-surface-border bg-surface p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-sm font-medium text-gray-100">
                      {opp.event.home_team} vs {opp.event.away_team}
                    </div>
                    <div className="text-xs text-gray-500">
                      {opp.event.competition} · {opp.sport_slug} · {opp.market_slug}
                      {opp.event.is_live && opp.event.live_minute != null && (
                        <>
                          {" "}
                          · min. {opp.event.live_minute}&apos; ({opp.event.live_score_home}-
                          {opp.event.live_score_away})
                        </>
                      )}
                    </div>
                    <div className="text-xs text-gray-500">
                      Detectada {formatDateTime(opp.detected_at)}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-lg font-semibold text-emerald-400">
                      {formatPercent(opp.roi_percent)} ROI
                    </div>
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap gap-2">
                  {opp.legs.map((leg, i) => (
                    <span
                      key={i}
                      className="rounded bg-surface-border/60 px-2 py-1 text-xs text-gray-200"
                    >
                      {operatorName(leg.operator_id)} · {leg.selection} @ {leg.odds}
                    </span>
                  ))}
                </div>

                <div className="mt-3 flex items-center gap-2">
                  <input
                    type="number"
                    min={1}
                    placeholder="Capital (COP)"
                    value={capitalByOpportunity[opp.id] ?? defaultStake}
                    onChange={(e) =>
                      setCapitalByOpportunity((prev) => ({ ...prev, [opp.id]: e.target.value }))
                    }
                    className="w-40 rounded-md border border-surface-border bg-surface-raised px-2 py-1.5 text-sm text-gray-100"
                  />
                  <Button onClick={() => execute(opp)} disabled={executingId === opp.id}>
                    {executingId === opp.id ? "Enviando..." : "Ejecutar"}
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
