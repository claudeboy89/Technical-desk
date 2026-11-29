import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../lib/api";
import { Settings } from "./Settings";

vi.mock("../lib/api", () => ({
  api: { get: vi.fn(), put: vi.fn() },
}));

const baseConfig = {
  scanner_enabled: false,
  prematch_scan_interval_seconds: 60,
  live_scan_interval_seconds: 15,
  min_roi_percent: 1.5,
  default_stake_cop: 1_000_000,
  real_execution_enabled: false,
};

describe("Settings page", () => {
  beforeEach(() => {
    vi.mocked(api.get).mockReset();
    vi.mocked(api.put).mockReset();
  });

  it("loads and displays the current runtime config", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: baseConfig });

    render(<Settings />);

    expect(await screen.findByText("Configuración")).toBeInTheDocument();
    expect(screen.getByText("deshabilitada (simulador)")).toBeInTheDocument();
    expect(screen.getByRole("checkbox")).not.toBeChecked();
  });

  it("toggling the switch and saving sends the update to the API", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: baseConfig });
    vi.mocked(api.put).mockResolvedValue({ data: { ...baseConfig, scanner_enabled: true } });

    render(<Settings />);
    await screen.findByText("Configuración");

    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByText("Guardar cambios"));

    await waitFor(() => expect(api.put).toHaveBeenCalledTimes(1));
    expect(api.put).toHaveBeenCalledWith(
      "/config",
      expect.objectContaining({ scanner_enabled: true }),
    );
    expect(await screen.findByText("Guardado.")).toBeInTheDocument();
  });

  it("shows an error banner when loading the config fails", async () => {
    vi.mocked(api.get).mockRejectedValue(new Error("network down"));

    render(<Settings />);

    expect(await screen.findByText("network down")).toBeInTheDocument();
  });

  it("marks real execution as enabled when the backend reports it", async () => {
    vi.mocked(api.get).mockResolvedValue({
      data: { ...baseConfig, real_execution_enabled: true },
    });

    render(<Settings />);

    expect(await screen.findByText("HABILITADA")).toBeInTheDocument();
  });

  it("changing the default stake and saving sends it to the API", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: baseConfig });
    vi.mocked(api.put).mockResolvedValue({ data: { ...baseConfig, default_stake_cop: 2_000_000 } });

    render(<Settings />);
    await screen.findByText("Configuración");

    const stakeInput = screen.getByDisplayValue("1000000");
    await userEvent.clear(stakeInput);
    await userEvent.type(stakeInput, "2000000");
    await userEvent.click(screen.getByText("Guardar cambios"));

    await waitFor(() => expect(api.put).toHaveBeenCalledTimes(1));
    expect(api.put).toHaveBeenCalledWith(
      "/config",
      expect.objectContaining({ default_stake_cop: 2000000 }),
    );
  });
});
