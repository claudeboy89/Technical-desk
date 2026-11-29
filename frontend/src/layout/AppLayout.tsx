import { NavLink, Outlet } from "react-router-dom";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard" },
  { to: "/scanner", label: "Scanner" },
  { to: "/opportunities/prematch", label: "Oportunidades prepartido" },
  { to: "/opportunities/live", label: "Oportunidades en vivo" },
  { to: "/execution", label: "Ejecución" },
  { to: "/history", label: "Historial" },
  { to: "/bankroll", label: "Capital" },
  { to: "/operators", label: "Operadores" },
  { to: "/agents", label: "Agentes" },
  { to: "/settings", label: "Configuración" },
];

export function AppLayout() {
  return (
    <div className="flex min-h-screen bg-surface text-gray-100">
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
      </aside>

      <div className="flex-1">
        <header className="flex items-center justify-between border-b border-surface-border bg-surface-raised px-4 py-3 md:hidden">
          <span className="font-semibold">Surebet Scanner</span>
        </header>
        <main className="p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
