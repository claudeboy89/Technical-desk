import { Route, Routes } from "react-router-dom";
import { AppLayout } from "./layout/AppLayout";
import { Dashboard } from "./pages/Dashboard";
import { PlaceholderPage } from "./pages/PlaceholderPage";

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<Dashboard />} />
        <Route
          path="/scanner"
          element={<PlaceholderPage title="Scanner" phase="Fase 5" />}
        />
        <Route
          path="/opportunities/prematch"
          element={
            <PlaceholderPage
              title="Oportunidades prepartido"
              phase="Fase 5"
            />
          }
        />
        <Route
          path="/opportunities/live"
          element={
            <PlaceholderPage title="Oportunidades en vivo" phase="Fase 5" />
          }
        />
        <Route
          path="/execution"
          element={<PlaceholderPage title="Ejecución" phase="Fase 5" />}
        />
        <Route
          path="/history"
          element={<PlaceholderPage title="Historial" phase="Fase 5" />}
        />
        <Route
          path="/bankroll"
          element={<PlaceholderPage title="Capital" phase="Fase 5" />}
        />
        <Route
          path="/operators"
          element={<PlaceholderPage title="Operadores" phase="Fase 5" />}
        />
        <Route
          path="/agents"
          element={<PlaceholderPage title="Agentes" phase="Fase 5" />}
        />
        <Route
          path="/settings"
          element={<PlaceholderPage title="Configuración" phase="Fase 5" />}
        />
      </Route>
    </Routes>
  );
}
