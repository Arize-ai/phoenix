import * as fs from "fs";
import * as os from "os";
import * as path from "path";
import { HttpError } from "@arizeai/phoenix-client";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  describeRequestError,
  outputPathProblem,
  writeStdout,
} from "../src/rawExport";

afterEach(() => {
  vi.restoreAllMocks();
});

function httpError(body: string, status: number, statusText: string) {
  return new HttpError(new Response(body, { status, statusText }));
}

describe("outputPathProblem", () => {
  it("accepts stdout and a file in an existing directory", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "px-raw-export-"));
    try {
      expect(outputPathProblem(undefined)).toBeNull();
      expect(outputPathProblem("-")).toBeNull();
      expect(outputPathProblem(path.join(dir, "out.csv"))).toBeNull();
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });

  it("names a directory or a missing parent before anything is downloaded", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "px-raw-export-"));
    try {
      expect(outputPathProblem(dir)).toContain("is a directory");
      expect(outputPathProblem(path.join(dir, "nope", "out.csv"))).toContain(
        "--output directory does not exist"
      );
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });
});

describe("describeRequestError", () => {
  it("shows a FastAPI detail, plain text, or the status line", async () => {
    expect(
      await describeRequestError(
        httpError('{"detail": "Experiment has no runs"}', 404, "Not Found")
      )
    ).toBe("Experiment has no runs (HTTP 404)");
    expect(
      await describeRequestError(
        httpError("Dataset not found", 404, "Not Found")
      )
    ).toBe("Dataset not found (HTTP 404)");
    expect(
      await describeRequestError(httpError("", 500, "Internal Server Error"))
    ).toBe("HTTP 500 Internal Server Error");
    expect(await describeRequestError(new Error("fetch failed"))).toBe(
      "fetch failed"
    );
  });
});

describe("writeStdout", () => {
  it("ends quietly when the reader closes the pipe (EPIPE)", () => {
    const exit = vi
      .spyOn(process, "exit")
      .mockImplementation((() => undefined) as never);
    vi.spyOn(process.stdout, "write").mockImplementation(() => {
      process.stdout.emit(
        "error",
        Object.assign(new Error("write EPIPE"), { code: "EPIPE" })
      );
      return false;
    });

    writeStdout("a,b\n1,2\n");

    expect(exit).toHaveBeenCalledWith(0);
  });

  it("still surfaces any other write error", () => {
    vi.spyOn(process.stdout, "write").mockImplementation(() => {
      process.stdout.emit(
        "error",
        Object.assign(new Error("write EIO"), { code: "EIO" })
      );
      return false;
    });

    expect(() => writeStdout("x")).toThrow("write EIO");
  });
});
