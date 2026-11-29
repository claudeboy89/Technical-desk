import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../lib/api";
import { Radar } from "./Radar";

vi.mock("../lib/api", () => ({
  api: { post: vi.fn() },
}));

describe("Radar page", () => {
  beforeEach(() => {
    vi.mocked(api.post).mockReset();
  });

  it("warns that alerts are not operable quotes, and has no execute action", () => {
    render(<Radar />);

    expect(
      screen.getByText(/NO son cuotas operables de ninguna casa colombiana/i),
    ).toBeInTheDocument();
    expect(screen.queryByText("Ejecutar")).not.toBeInTheDocument();
  });

  it("runs a scan and lists detected alerts with their international bookmakers", async () => {
    vi.mocked(api.post).mockResolvedValue({
      data: {
        events_checked: 5,
        alerts_found: [
          {
            id: "alert-1",
            sport_key: "soccer_epl",
            competition: "EPL",
            home_team: "Team A",
            away_team: "Team B",
            starts_at: "2026-12-01T20:00:00Z",
            legs: [
              { bookmaker: "betsson", selection: "1", odds: "2.10" },
              { bookmaker: "coral", selection: "2", odds: "4.20" },
            ],
            implied_probability_sum: 0.95,
            roi_percent: 5.26,
            detected_at: "2026-11-29T16:00:00Z",
          },
        ],
      },
    });

    render(<Radar />);
    await userEvent.click(screen.getByText("Escanear ahora"));

    expect(await screen.findByText("Team A vs Team B")).toBeInTheDocument();
    expect(screen.getByText("betsson · 1 @ 2.10")).toBeInTheDocument();
    expect(screen.getByText("5 eventos revisados en el último escaneo.")).toBeInTheDocument();
  });

  it("shows an error banner when the scan fails", async () => {
    vi.mocked(api.post).mockRejectedValue(new Error("THE_ODDS_API_KEY no está configurada"));

    render(<Radar />);
    await userEvent.click(screen.getByText("Escanear ahora"));

    expect(await screen.findByText("THE_ODDS_API_KEY no está configurada")).toBeInTheDocument();
  });
});
