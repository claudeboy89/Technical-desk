import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Button, Card, EmptyState, ErrorBanner } from "../components/ui";
import { api } from "../lib/api";
import { apiErrorMessage } from "../lib/apiError";
import { formatCOP, formatDateTime, formatPercent } from "../lib/format";
import type { Execution } from "../types";

const CLOSED_STATUSES = new Set(["completed", "failed", "cancelled", "closed_with_exposure"]);

function toCsv(executions: Execution[]): string {
  const headers = [
    "id",
    "estado",
    "capital_solicitado",
    "roi_revalidado",
    "beneficio_estimado",
    "creada",
    "cerrada",
  ];
  const rows = executions.map((e) =>
    [
      e.id,
      e.status,
      e.requested_capital,
      e.revalidated_roi_percent ?? "",
      e.expected_profit ?? "",
      e.created_at,
      e.closed_at ?? "",
    ].join(","),
  );
  return [headers.join(","), ...rows].join("\n");
}

function downloadCsv(executions: Execution[]) {
  const blob = new Blob([toCsv(executions)], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `historial-ejecuciones-${new Date().toISOString().slice(0, 10)}.csv`;
  link.click();
  URL.revokeObjectURL(url);
}

export function History() {
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get<Execution[]>("/executions")
      .then((res) => setExecutions(res.data.filter((e) => CLOSED_STATUSES.has(e.status))))
      .catch((err) => setError(apiErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold text-gray-100">Historial</h1>
        <Button variant="secondary" disabled={executions.length === 0} onClick={() => downloadCsv(executions)}>
          Exportar CSV
        </Button>
      </div>
      <ErrorBanner message={error} />

      <Card>
        {loading ? (
          <p className="text-sm text-gray-500">Cargando...</p>
        ) : executions.length === 0 ? (
          <EmptyState>Todavía no hay operaciones cerradas.</EmptyState>
        ) : (
          <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-surface-border text-xs uppercase text-gray-500">
                <th className="py-2">Cerrada</th>
                <th>Capital</th>
                <th>ROI</th>
                <th>Beneficio estimado</th>
                <th>Estado</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {executions.map((ex) => (
                <tr key={ex.id} className="border-b border-surface-border/60">
                  <td className="py-2 text-gray-300">{formatDateTime(ex.closed_at)}</td>
                  <td className="text-gray-300">{formatCOP(ex.requested_capital)}</td>
                  <td className="text-gray-300">
                    {ex.revalidated_roi_percent ? formatPercent(ex.revalidated_roi_percent) : "—"}
                  </td>
                  <td className="text-gray-300">
                    {ex.expected_profit ? formatCOP(ex.expected_profit) : "—"}
                  </td>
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
