import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it } from "vitest";
import { clearToken, setToken } from "../lib/auth";
import { RequireAuth } from "./RequireAuth";

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/login" element={<div>Pantalla de login</div>} />
        <Route element={<RequireAuth />}>
          <Route path="/" element={<div>Contenido protegido</div>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

afterEach(() => {
  clearToken();
});

describe("RequireAuth", () => {
  it("redirects to /login when there is no token", () => {
    renderAt("/");
    expect(screen.getByText("Pantalla de login")).toBeInTheDocument();
    expect(screen.queryByText("Contenido protegido")).not.toBeInTheDocument();
  });

  it("renders the protected content when a token is present", () => {
    setToken("a-valid-looking-token");
    renderAt("/");
    expect(screen.getByText("Contenido protegido")).toBeInTheDocument();
  });
});
