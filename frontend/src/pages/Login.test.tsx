import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../lib/api";
import { clearToken, getToken } from "../lib/auth";
import { Login } from "./Login";

vi.mock("../lib/api", () => ({
  api: { post: vi.fn() },
}));

function renderLogin() {
  return render(
    <MemoryRouter initialEntries={["/login"]}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/" element={<div>Dashboard protegido</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("Login page", () => {
  beforeEach(() => {
    vi.mocked(api.post).mockReset();
  });

  afterEach(() => {
    clearToken();
  });

  it("stores the token and navigates home on a successful login", async () => {
    vi.mocked(api.post).mockResolvedValue({
      data: { access_token: "a.jwt.token", token_type: "bearer" },
    });

    renderLogin();
    await userEvent.type(screen.getByLabelText(/correo/i), "user@example.com");
    await userEvent.type(screen.getByLabelText(/contraseña/i), "correct-password");
    await userEvent.click(screen.getByText("Ingresar"));

    await waitFor(() => expect(getToken()).toBe("a.jwt.token"));
    expect(api.post).toHaveBeenCalledWith("/auth/login", {
      email: "user@example.com",
      password: "correct-password",
    });
    expect(await screen.findByText("Dashboard protegido")).toBeInTheDocument();
  });

  it("shows an error and does not store a token on failed login", async () => {
    vi.mocked(api.post).mockRejectedValue({
      isAxiosError: true,
      response: { data: { detail: "Incorrect email or password" } },
    });

    renderLogin();
    await userEvent.type(screen.getByLabelText(/correo/i), "user@example.com");
    await userEvent.type(screen.getByLabelText(/contraseña/i), "wrong-password");
    await userEvent.click(screen.getByText("Ingresar"));

    expect(await screen.findByText("Incorrect email or password")).toBeInTheDocument();
    expect(getToken()).toBeNull();
    expect(screen.queryByText("Dashboard protegido")).not.toBeInTheDocument();
  });
});
