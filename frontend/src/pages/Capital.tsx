import { useEffect, useState } from "react";
import { Card, ErrorBanner } from "../components/ui";
import { api } from "../lib/api";
import { apiErrorMessage } from "../lib/apiError";
import { formatCOP } from "../lib/format";
import type { Bankroll } from "../types";

function Stat({ label, value, tone }: { label: string; value: string; tone?: string }) {
  return (
    <div className="rounded-md border border-surface-border bg-surface p-4">
      <div className="text-xs uppercase tracking-wide text-gray-500">{label}</div>
      <div className={`mt-1 text-2xl font-semibold ${tone ?? "text-gray-100"}`}>{value}</div>
    </div>
  );
}

export function Capital() {
  const [bankroll, setBankroll] = useState<Bankroll | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<Bankroll>("/bankroll")
      .then((res) => setBankroll(res.data))
      .catch((err) => setError(apiErrorMessage(err)));
  }, []);

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold text-gray-100">Capital</h1>
      <ErrorBanner message={error} />

      {bankroll && (
        <>
          <Card title="Resumen">
            <div className="grid grid-cols-2 gap-4 md:grid-cols-3">
              <Stat label="Disponible" value={formatCOP(bankroll.available_capital)} tone="text-emerald-400" />
              <Stat label="Reservado" value={formatCOP(bankroll.reserved_capital)} tone="text-amber-400" />
              <Stat label="Comprometido" value={formatCOP(bankroll.committed_capital)} tone="text-sky-400" />
              <Stat label="Ganancia realizada" value={formatCOP(bankroll.realized_profit)} tone="text-emerald-400" />
              <Stat label="Pérdida realizada" value={formatCOP(bankroll.realized_loss)} tone="text-red-400" />
              <Stat
                label="Capital total"
                value={formatCOP(
                  Number(bankroll.available_capital) +
                    Number(bankroll.reserved_capital) +
                    Number(bankroll.committed_capital),
                )}
              />
            </div>
          </Card>
          <p className="text-xs text-gray-500">
            Una apuesta no se cuenta como ganancia hasta que su resultado queda liquidado.
            Rentabilidad por operador, deporte y modalidad (prepartido/en vivo) llegará cuando
            existan operaciones liquidadas suficientes para desglosar.
          </p>
        </>
      )}
    </div>
  );
}
