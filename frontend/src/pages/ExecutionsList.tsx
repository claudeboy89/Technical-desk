import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Card, EmptyState, ErrorBanner } from "../components/ui";
import { api } from "../lib/api";
import { apiErrorMessage } from "../lib/apiError";
import { formatCOP, formatDateTime } from "../lib/format";
import type { Execution } from "../types";

const ACTIVE_STATUSES = new Set([
  "selected",
  "validating",
  "prepared",
  "authorized",
  "submitting",
  "partial",
]);

export function ExecutionsList() {
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get<Execution[]>("/executions")
      .then((res) => setExecutions(res.data.filter((e) => ACTIVE_STATUSES.has(e.status))))
      .catch((err) => setError(apiErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold text-gray-100">Ejecución</h1>
      <p className="text-sm text-gray-400">
        Operaciones en curso. Selecciona una oportunidad en "Oportunidades prepartido" o "en
        vivo" para iniciar una nueva.
      </p>
      <ErrorBanner message={error} />

      <Card>
        {loading ? (
          <p className="text-sm text-gray-500">Cargando...</p>
        ) : executions.length === 0 ? (
          <EmptyState>No hay ejecuciones en curso.</EmptyState>
        ) : (
          <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-surface-border text-xs uppercase text-gray-500">
                <th className="py-2">Creada</th>
                <th>Capital</th>
                <th>Estado</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {executions.map((ex) => (
                <tr key={ex.id} className="border-b border-surface-border/60">
                  <td className="py-2 text-gray-300">{formatDateTime(ex.created_at)}</td>
                  <td className="text-gray-300">{formatCOP(ex.requested_capital)}</td>
                  <td>
                    <Badge value={ex.status} />
                  </td>
                  <td className="text-right">
                    <Link to={`/execution/${ex.id}`} className="text-sm text-emerald-400 hover:underline">
                      Ver detalle →
                    </Link>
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
