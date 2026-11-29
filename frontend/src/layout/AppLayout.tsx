import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { clearToken } from "../lib/auth";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard" },
  { to: "/scanner", label: "Scanner" },
  { to: "/opportunities/prematch", label: "Oportunidades prepartido" },
  { to: "/opportunities/live", label: "Oportunidades en vivo" },
  { to: "/radar", label: "Radar (experimental)" },
  { to: "/execution", label: "Ejecución" },
  { to: "/history", label: "Historial" },
  { to: "/bankroll", label: "Capital" },
  { to: "/operators", label: "Operadores" },
  { to: "/agents", label: "Agentes" },
  { to: "/settings", label: "Configuración" },
];

export function AppLayout() {
  const location = useLocation();
  const navigate = useNavigate();
  const currentNavTo =
    NAV_ITEMS.find((item) => item.to === location.pathname)?.to ?? "/";
  const [userEmail, setUserEmail] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<{ email: string }>("/auth/me")
      .then((res) => setUserEmail(res.data.email))
      .catch(() => setUserEmail(null));
  }, []);

  const logout = () => {
    clearToken();
    navigate("/login", { replace: true });
  };

  return (
    <div className="flex min-h-screen flex-col bg-surface text-gray-100 md:flex-row">
      <aside className="hidden w-60 flex-col border-r border-surface-border bg-surface-raised p-4 md:flex">
        <div className="mb-6 px-2 text-lg font-semibold tracking-tight">
          Surebet Scanner
        </div>
        <nav className="flex flex-col gap-1">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `rounded-md px-3 py-2 text-sm transition-colors ${
                  isActive
                    ? "bg-emerald-500/10 text-emerald-400"
                    : "text-gray-300 hover:bg-surface-border/60"
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="mt-auto space-y-2 border-t border-surface-border pt-4">
          {userEmail && <p className="truncate px-2 text-xs text-gray-500">{userEmail}</p>}
          <button
            onClick={logout}
            className="w-full rounded-md px-3 py-2 text-left text-sm text-gray-300 hover:bg-surface-border/60"
          >
            Cerrar sesión
          </button>
        </div>
      </aside>

      <div className="flex-1 overflow-x-hidden">
        <header className="flex items-center justify-between gap-3 border-b border-surface-border bg-surface-raised px-4 py-3 md:hidden">
          <span className="shrink-0 font-semibold">Surebet Scanner</span>
          <select
            value={currentNavTo}
            onChange={(e) => navigate(e.target.value)}
            className="min-w-0 flex-1 rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
            aria-label="Navegación"
          >
            {NAV_ITEMS.map((item) => (
              <option key={item.to} value={item.to}>
                {item.label}
              </option>
            ))}
          </select>
          <button
            onClick={logout}
            className="shrink-0 rounded-md border border-surface-border px-2 py-1.5 text-xs text-gray-300"
          >
            Salir
          </button>
        </header>
        <main className="p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
