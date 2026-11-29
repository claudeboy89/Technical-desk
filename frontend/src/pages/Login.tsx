import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Button, Card, ErrorBanner } from "../components/ui";
import { api } from "../lib/api";
import { apiErrorMessage } from "../lib/apiError";
import { setToken } from "../lib/auth";

export function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const res = await api.post("/auth/login", { email, password });
      setToken(res.data.access_token);
      const from = (location.state as { from?: { pathname: string; search: string } })?.from;
      navigate(from ? `${from.pathname}${from.search}` : "/", { replace: true });
    } catch (err) {
      setError(apiErrorMessage(err, "No se pudo iniciar sesión."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-surface px-4">
      <div className="w-full max-w-sm">
        <h1 className="mb-6 text-center text-xl font-semibold text-gray-100">Surebet Scanner</h1>
        <Card title="Iniciar sesión">
          <form onSubmit={submit} className="space-y-4">
            <div>
              <label htmlFor="login-email" className="mb-1 block text-xs text-gray-400">
                Correo
              </label>
              <input
                id="login-email"
                type="email"
                required
                autoFocus
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
              />
            </div>
            <div>
              <label htmlFor="login-password" className="mb-1 block text-xs text-gray-400">
                Contraseña
              </label>
              <input
                id="login-password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
              />
            </div>
            <ErrorBanner message={error} />
            <Button type="submit" disabled={submitting} className="w-full">
              {submitting ? "Ingresando..." : "Ingresar"}
            </Button>
            <p className="text-center text-xs text-gray-500">
              ¿No tienes cuenta?{" "}
              <Link to="/register" className="text-emerald-400 hover:underline">
                Crear una
              </Link>
            </p>
          </form>
        </Card>
      </div>
    </div>
  );
}
