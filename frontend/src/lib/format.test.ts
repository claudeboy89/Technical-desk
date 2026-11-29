import { describe, expect, it } from "vitest";
import { formatAge, formatCOP, formatDateTime, formatPercent } from "./format";

describe("formatCOP", () => {
  it("formats a numeric value as Colombian pesos with no decimals", () => {
    const result = formatCOP(1000000);
    expect(result).toContain("1.000.000");
    expect(result).toMatch(/\$/);
  });

  it("accepts a string value", () => {
    expect(formatCOP("443826.48")).toContain("443.826");
  });

  it("returns an em dash for an unparseable value", () => {
    expect(formatCOP("not-a-number")).toBe("—");
  });
});

describe("formatPercent", () => {
  it("formats with two decimals by default", () => {
    expect(formatPercent(10.95662)).toBe("10.96%");
  });

  it("respects a custom digit count", () => {
    expect(formatPercent(10.95662, 4)).toBe("10.9566%");
  });

  it("accepts a string value", () => {
    expect(formatPercent("5")).toBe("5.00%");
  });

  it("returns an em dash for an unparseable value", () => {
    expect(formatPercent("abc")).toBe("—");
  });
});

describe("formatDateTime", () => {
  it("returns an em dash for null or undefined", () => {
    expect(formatDateTime(null)).toBe("—");
    expect(formatDateTime(undefined)).toBe("—");
  });

  it("formats a valid ISO timestamp as a non-empty string", () => {
    const result = formatDateTime("2026-01-01T12:00:00Z");
    expect(result).not.toBe("—");
    expect(result.length).toBeGreaterThan(0);
  });
});

describe("formatAge", () => {
  it("returns an em dash for null or undefined", () => {
    expect(formatAge(null)).toBe("—");
    expect(formatAge(undefined)).toBe("—");
  });

  it("formats a few seconds ago in seconds", () => {
    const fiveSecondsAgo = new Date(Date.now() - 5000).toISOString();
    expect(formatAge(fiveSecondsAgo)).toMatch(/^\ds$/);
  });

  it("formats a few minutes ago in minutes", () => {
    const fiveMinutesAgo = new Date(Date.now() - 5 * 60 * 1000).toISOString();
    expect(formatAge(fiveMinutesAgo)).toBe("5m");
  });

  it("formats a few hours ago in hours", () => {
    const twoHoursAgo = new Date(Date.now() - 2 * 3600 * 1000).toISOString();
    expect(formatAge(twoHoursAgo)).toBe("2h");
  });

  it("never returns a negative age for a timestamp slightly in the future", () => {
    const justAhead = new Date(Date.now() + 500).toISOString();
    expect(formatAge(justAhead)).toBe("0s");
  });
});
