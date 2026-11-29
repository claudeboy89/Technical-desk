import { AxiosError, AxiosHeaders } from "axios";
import { describe, expect, it } from "vitest";
import { apiErrorMessage } from "./apiError";

function makeAxiosError(responseData: unknown, status = 400): AxiosError {
  return new AxiosError(
    "Request failed",
    "ERR_BAD_REQUEST",
    undefined,
    undefined,
    {
      data: responseData,
      status,
      statusText: "Bad Request",
      headers: new AxiosHeaders(),
      config: { headers: new AxiosHeaders() },
    },
  );
}

describe("apiErrorMessage", () => {
  it("extracts a plain string detail (our own HTTPException responses)", () => {
    const error = makeAxiosError({ detail: "no_arbitrage: implied probability sum is 1.02" });
    expect(apiErrorMessage(error)).toBe("no_arbitrage: implied probability sum is 1.02");
  });

  it("joins FastAPI's own validation-error list shape into a readable message", () => {
    const error = makeAxiosError({
      detail: [
        { loc: ["body", "capital"], msg: "field required", type: "missing" },
        { loc: ["body", "surebet_id"], msg: "invalid uuid", type: "value_error" },
      ],
    });
    expect(apiErrorMessage(error)).toBe("capital: field required; surebet_id: invalid uuid");
  });

  it("falls back to the axios error message when there is no usable detail", () => {
    const error = makeAxiosError({});
    expect(apiErrorMessage(error)).toBe("Request failed");
  });

  it("falls back to a plain Error's message", () => {
    expect(apiErrorMessage(new Error("boom"))).toBe("boom");
  });

  it("falls back to the given fallback for a totally unknown value", () => {
    expect(apiErrorMessage("not an error object", "default message")).toBe("default message");
  });

  it("uses the default fallback text when none is given", () => {
    expect(apiErrorMessage(null)).toBe("Ocurrió un error inesperado.");
  });
});
