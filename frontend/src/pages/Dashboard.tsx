import { useEffect, useState } from "react";
import { api } from "../lib/api";

interface Operator {
  id: string;
  slug: string;
  name: string;
  status: string;
}

export function Dashboard() {
  const [apiStatus, setApiStatus] = useState<"checking" | "ok" | "down">(
    "checking",
  );
  const [operators, setOperators] = useState<Operator[]>([]);

  useEffect(() => {
    api
      .get("/health")
      .then(() => setApiStatus("ok"))
      .catch(() => setApiStatus("down"));

    api
      .get<Operator[]>("/operators")
      .then((res) => setOperators(res.data))
      .catch(() => setOperators([]));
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

      <div className="rounded-lg border border-surface-border bg-surface-raised p-6">
        <h2 className="text-lg font-medium text-gray-100">Operadores</h2>
        <ul className="mt-3 divide-y divide-surface-border">
          {operators.map((op) => (
            <li
              key={op.id}
              className="flex items-center justify-between py-2 text-sm"
            >
              <span>{op.name}</span>
              <span className="rounded bg-surface-border px-2 py-0.5 text-xs uppercase tracking-wide text-gray-300">
                {op.status}
              </span>
            </li>
          ))}
          {operators.length === 0 && (
            <li className="py-2 text-sm text-gray-500">
              No hay operadores disponibles aún.
            </li>
          )}
        </ul>
      </div>
    </div>
  );
}
