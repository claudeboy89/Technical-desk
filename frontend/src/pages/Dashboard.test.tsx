import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../lib/api";
import { Dashboard } from "./Dashboard";

vi.mock("../lib/api", () => ({
  api: { get: vi.fn() },
}));

describe("Dashboard page", () => {
  beforeEach(() => {
    vi.mocked(api.get).mockReset();
  });

  it("shows the operator's agent status, not the unused Operator.status field", async () => {
    // Operator.status is never updated once an agent starts/stops (only
    // Agent.status is, by app/services/scanner.py) — it stays "paused" from
    // creation regardless of whether the agent is actually running.
    vi.mocked(api.get).mockImplementation((path: string) => {
      if (path === "/health") return Promise.resolve({ data: {} });
      if (path === "/operators") {
        return Promise.resolve({
          data: [{ id: "op-1", name: "1xBet", status: "paused" }],
        });
      }
      if (path === "/agents") {
        return Promise.resolve({
          data: [{ id: "agent-1", operator_id: "op-1", status: "running" }],
        });
      }
      if (path === "/bankroll") return Promise.resolve({ data: { available_capital: "0" } });
      return Promise.resolve({ data: [] });
    });

    render(<Dashboard />);

    expect(await screen.findByText("1xBet")).toBeInTheDocument();
    expect(screen.getByText("running")).toBeInTheDocument();
    expect(screen.queryByText("paused")).not.toBeInTheDocument();
  });
});
