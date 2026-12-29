import { describe, expect, it } from "vitest";

import { toObjectHeaders } from "../../src/utils/toObjectHeaders";

describe("toObjectHeaders", () => {
  it("keeps entries from a plain object and drops nullish values", () => {
    expect(
      toObjectHeaders({ authorization: "Bearer key", skipped: undefined })
    ).toEqual({ authorization: "Bearer key" });
  });

  it("converts an array of tuples", () => {
    expect(toObjectHeaders([["authorization", "Bearer key"]])).toEqual({
      authorization: "Bearer key",
    });
  });

  it("converts a Headers instance", () => {
    expect(
      toObjectHeaders(new Headers({ Authorization: "Bearer key" }))
    ).toEqual({ authorization: "Bearer key" });
  });
});
