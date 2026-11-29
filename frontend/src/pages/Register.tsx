import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Button, Card, ErrorBanner } from "../components/ui";
import { api } from "../lib/api";
import { apiErrorMessage } from "../lib/apiError";
import { setToken } from "../lib/auth";

export function Register() {
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await api.post("/auth/register", {
        email,
        password,
        full_name: fullName || undefined,
      });
      const login = await api.post("/auth/login", { email, password });
      setToken(login.data.access_token);
      navigate("/", { replace: true });
    } catch (err) {
      setError(apiErrorMessage(err, "No se pudo crear la cuenta."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-surface px-4">
      <div className="w-full max-w-sm">
        <h1 className="mb-6 text-center text-xl font-semibold text-gray-100">Surebet Scanner</h1>
        <Card title="Crear cuenta">
          <form onSubmit={submit} className="space-y-4">
            <div>
              <label htmlFor="register-name" className="mb-1 block text-xs text-gray-400">
                Nombre (opcional)
              </label>
              <input
                id="register-name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
              />
            </div>
            <div>
              <label htmlFor="register-email" className="mb-1 block text-xs text-gray-400">
                Correo
              </label>
              <input
                id="register-email"
                type="email"
                required
                autoFocus
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
              />
            </div>
            <div>
              <label htmlFor="register-password" className="mb-1 block text-xs text-gray-400">
                Contraseña (mínimo 8 caracteres)
              </label>
              <input
                id="register-password"
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-md border border-surface-border bg-surface px-2 py-1.5 text-sm text-gray-100"
              />
            </div>
            <ErrorBanner message={error} />
            <Button type="submit" disabled={submitting} className="w-full">
              {submitting ? "Creando..." : "Crear cuenta"}
            </Button>
            <p className="text-center text-xs text-gray-500">
              ¿Ya tienes cuenta?{" "}
              <Link to="/login" className="text-emerald-400 hover:underline">
                Ingresar
              </Link>
            </p>
          </form>
        </Card>
      </div>
    </div>
  );
}
