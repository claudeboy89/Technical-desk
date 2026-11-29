import { isAxiosError } from "axios";

interface FastApiValidationError {
  loc?: (string | number)[];
  msg?: string;
}

export function apiErrorMessage(error: unknown, fallback = "Ocurrió un error inesperado."): string {
  if (isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      // FastAPI's own request-validation errors (422) come back as a list
      // of {loc, msg, type}, not a plain string.
      const messages = (detail as FastApiValidationError[])
        .map((d) => (d.loc ? `${d.loc[d.loc.length - 1]}: ${d.msg}` : d.msg))
        .filter(Boolean);
      if (messages.length > 0) return messages.join("; ");
    }
    if (error.message) return error.message;
  }
  if (error instanceof Error) return error.message;
  return fallback;
}
