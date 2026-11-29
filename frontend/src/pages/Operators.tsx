import { useEffect, useState } from "react";
import { Badge, Button, Card, EmptyState, ErrorBanner } from "../components/ui";
import { apiErrorMessage } from "../lib/apiError";
import { api } from "../lib/api";
import type { ConnectorType, Operator, OperatorStatus } from "../types";

const STATUS_OPTIONS: OperatorStatus[] = ["active", "paused", "disabled", "error"];
const CONNECTOR_OPTIONS: ConnectorType[] = [
  "simulated",
  "official_api",
  "authorized_feed",
  "public_source",
  "browser_automation",
];

export function Operators() {
  const [operators, setOperators] = useState<Operator[]>([]);
  const [sessionStatus, setSessionStatus] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [country, setCountry] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const load = () => {
    setLoading(true);
    api
      .get<Operator[]>("/operators")
      .then(async (res) => {
        setOperators(res.data);
        const statuses = await Promise.all(
          res.data.map((op) =>
            api
              .get(`/operators/${op.id}/session`)
              .then(() => [op.id, true] as const)
              .catch(() => [op.id, false] as const),
          ),
        );
        setSessionStatus(Object.fromEntries(statuses));
      })
      .catch((err) => setError(apiErrorMessage(err)))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const createOperator = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await api.post("/operators", { name, slug: slug || undefined, country: country || undefined });
      setName("");
      setSlug("");
      setCountry("");
      setFormOpen(false);
      load();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const updateStatus = async (operator: Operator, status: OperatorStatus) => {
    try {
      await api.patch(`/operators/${operator.id}`, { status });
      load();
    } catch (err) {
      setError(apiErrorMessage(err));
    }
  };

  const updateConnector = async (operator: Operator, connector_type: ConnectorType) => {
    try {
      await api.patch(`/operators/${operator.id}`, { connector_type });
      load();
    } catch (err) {
      setError(apiErrorMessage(err));
    }
  };

  const toggleVerified = async (operator: Operator) => {
    const next = !operator.connector_verified;
    if (
      next &&
      !confirm(
        `¿Confirmas que el conector real de ${operator.name} fue revisado (permisos, seguridad y funcionamiento) y puede marcarse como verificado? Esta acción queda auditada.`,
      )
    ) {
      return;
    }
    try {
      await api.patch(`/operators/${operator.id}`, { connector_verified: next });
      load();
    } catch (err) {
      setError(apiErrorMessage(err));
    }
  };

  const configureSession = async (operator: Operator) => {
    const username = prompt(`Usuario/API key para ${operator.name}:`);
    if (!username) return;
    const password = prompt(`Contraseña/secreto para ${operator.name} (quedará cifrado):`) ?? "";
    try {
      await api.put(`/operators/${operator.id}/session`, {
        credentials: { username, password },
      });
      load();
    } catch (err) {
      setError(apiErrorMessage(err));
    }
  };

  const clearSession = async (operator: Operator) => {
    if (!confirm(`¿Eliminar la sesión guardada de ${operator.name}?`)) return;
    try {
      await api.delete(`/operators/${operator.id}/session`);
      load();
    } catch (err) {
      setError(apiErrorMessage(err));
    }
  };

  const remove = async (operator: Operator) => {
    if (!confirm(`¿Eliminar el operador ${operator.name}?`)) return;
    try {
      await api.delete(`/operators/${operator.id}`);
      load();
    } catch (err) {
      setError(apiErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold text-gray-100">Operadores</h1>
        <Button onClick={() => setFormOpen((v) => !v)}>
          {formOpen ? "Cancelar" : "Agregar operador"}
        </Button>
      </div>

      <ErrorBanner message={error} />

      {formOpen && (
        <Card title="Nuevo operador">
          <form onSubmit={createOperator} className="flex flex-wrap items-end gap-3">
            <div>
              <label className="mb-1 block text-xs text-gray-400">Nombre</label>
              <input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-gray-400">Slug (opcional)</label>
              <input
                value={slug}
                onChange={(e) => setSlug(e.target.value)}
                className="rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-gray-400">País</label>
              <input
                value={country}
                onChange={(e) => setCountry(e.target.value)}
                className="rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
              />
            </div>
            <Button type="submit" disabled={submitting}>
              {submitting ? "Creando..." : "Crear"}
            </Button>
          </form>
        </Card>
      )}

      <Card>
        {loading ? (
          <p className="text-sm text-gray-500">Cargando...</p>
        ) : operators.length === 0 ? (
          <EmptyState>No hay operadores configurados todavía.</EmptyState>
        ) : (
          <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-surface-border text-xs uppercase text-gray-500">
                <th className="py-2">Nombre</th>
                <th>País</th>
                <th>Conector</th>
                <th>Verificado</th>
                <th>Sesión</th>
                <th>Estado</th>
                <th>Errores</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {operators.map((op) => (
                <tr key={op.id} className="border-b border-surface-border/60">
                  <td className="py-2">
                    <div className="font-medium text-gray-100">{op.name}</div>
                    <div className="text-xs text-gray-500">{op.slug}</div>
                  </td>
                  <td className="text-gray-300">{op.country ?? "—"}</td>
                  <td>
                    <select
                      value={op.connector_type}
                      onChange={(e) => updateConnector(op, e.target.value as ConnectorType)}
                      className="rounded border border-surface-border bg-surface px-1.5 py-1 text-xs text-gray-200"
                    >
                      {CONNECTOR_OPTIONS.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <label className="flex items-center gap-1.5 text-xs text-gray-300">
                      <input
                        type="checkbox"
                        checked={op.connector_verified}
                        onChange={() => toggleVerified(op)}
                      />
                      {op.connector_verified ? "Sí" : "No"}
                    </label>
                  </td>
                  <td>
                    {sessionStatus[op.id] ? (
                      <div className="flex items-center gap-2">
                        <Badge value="guardada" />
                        <Button variant="danger" onClick={() => clearSession(op)}>
                          Borrar
                        </Button>
                      </div>
                    ) : (
                      <Button variant="secondary" onClick={() => configureSession(op)}>
                        Configurar
                      </Button>
                    )}
                  </td>
                  <td>
                    <select
                      value={op.status}
                      onChange={(e) => updateStatus(op, e.target.value as OperatorStatus)}
                      className="rounded border border-surface-border bg-surface px-1.5 py-1 text-xs"
                    >
                      {STATUS_OPTIONS.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="text-gray-300">{op.error_count}</td>
                  <td className="text-right">
                    <Button variant="danger" onClick={() => remove(op)}>
                      Eliminar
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
