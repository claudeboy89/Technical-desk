import { Route, Routes } from "react-router-dom";
import { AppLayout } from "./layout/AppLayout";
import { Agents } from "./pages/Agents";
import { Capital } from "./pages/Capital";
import { Dashboard } from "./pages/Dashboard";
import { ExecutionDetail } from "./pages/ExecutionDetail";
import { ExecutionsList } from "./pages/ExecutionsList";
import { History } from "./pages/History";
import { Operators } from "./pages/Operators";
import { Opportunities } from "./pages/Opportunities";
import { Scanner } from "./pages/Scanner";
import { Settings } from "./pages/Settings";

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<Dashboard />} />
        <Route path="/scanner" element={<Scanner />} />
        <Route path="/opportunities/prematch" element={<Opportunities phase="prematch" />} />
        <Route path="/opportunities/live" element={<Opportunities phase="live" />} />
        <Route path="/execution" element={<ExecutionsList />} />
        <Route path="/execution/:id" element={<ExecutionDetail />} />
        <Route path="/history" element={<History />} />
        <Route path="/bankroll" element={<Capital />} />
        <Route path="/operators" element={<Operators />} />
        <Route path="/agents" element={<Agents />} />
        <Route path="/settings" element={<Settings />} />
      </Route>
    </Routes>
  );
}
