import { afterEach, describe, expect, it } from "vitest";
import { clearToken, getToken, isAuthenticated, setToken } from "./auth";

afterEach(() => {
  clearToken();
});

describe("auth token storage", () => {
  it("has no token by default", () => {
    expect(getToken()).toBeNull();
    expect(isAuthenticated()).toBe(false);
  });

  it("persists a token once set", () => {
    setToken("abc.def.ghi");
    expect(getToken()).toBe("abc.def.ghi");
    expect(isAuthenticated()).toBe(true);
  });

  it("removes the token on clear", () => {
    setToken("abc.def.ghi");
    clearToken();
    expect(getToken()).toBeNull();
    expect(isAuthenticated()).toBe(false);
  });

  it("overwrites a previous token", () => {
    setToken("first-token");
    setToken("second-token");
    expect(getToken()).toBe("second-token");
  });
});
