/**
 * Helpers for commands that export a server-rendered file (CSV, JSON, JSONL) verbatim.
 */

import * as fs from "node:fs";
import * as path from "node:path";
import { HttpError } from "@arizeai/phoenix-client";

/** `--output -` means stdout, as it does for most CLIs. */
const STDOUT_PATH = "-";

/**
 * Why `--output` cannot be written, or null if it can. Checked before the download, so a bad
 * path fails fast instead of after a large export has already arrived.
 */
export function outputPathProblem(output: string | undefined): string | null {
  if (!output || output === STDOUT_PATH) {
    return null;
  }
  const target = path.resolve(output);
  if (fs.existsSync(target) && fs.statSync(target).isDirectory()) {
    return `--output ${output} is a directory; pass a file path.`;
  }
  const parent = path.dirname(target);
  if (!fs.existsSync(parent) || !fs.statSync(parent).isDirectory()) {
    return `--output directory does not exist: ${parent}`;
  }
  return null;
}

let epipeGuarded = false;

/**
 * Write the body to stdout exactly as the server returned it. A reader that stops early
 * (`| head`) closes the pipe; end quietly then, as `console.log` does, instead of crashing
 * with an EPIPE stack trace.
 */
export function writeStdout(data: string): void {
  if (!epipeGuarded) {
    epipeGuarded = true;
    process.stdout.on("error", (error: NodeJS.ErrnoException) => {
      if (error.code !== "EPIPE") {
        throw error;
      }
      process.exit(0);
    });
  }
  process.stdout.write(data);
}

/** Write the export to `--output`, or to stdout when it is unset or `-`. */
export function writeExport({
  data,
  output,
}: {
  data: string;
  output: string | undefined;
}): "file" | "stdout" {
  if (output && output !== STDOUT_PATH) {
    fs.writeFileSync(output, data, "utf-8");
    return "file";
  }
  writeStdout(data);
  return "stdout";
}

/**
 * The message for a failed request. The client throws `HttpError` on any non-2xx response
 * before the body is read, so its status line hides the server's reason ("Dataset not
 * found"); read the body, a FastAPI `{"detail": ...}` or plain text, and show that instead.
 */
export async function describeRequestError(error: unknown): Promise<string> {
  if (error instanceof HttpError) {
    const reason = await readReason(error.response);
    return reason
      ? `${reason} (HTTP ${error.status})`
      : `HTTP ${error.status} ${error.statusText}`;
  }
  return error instanceof Error ? error.message : String(error);
}

async function readReason(response: Response): Promise<string> {
  let text: string;
  try {
    text = (await response.clone().text()).trim();
  } catch {
    return "";
  }
  try {
    const parsed: unknown = JSON.parse(text);
    if (parsed !== null && typeof parsed === "object" && "detail" in parsed) {
      const detail = (parsed as { detail: unknown }).detail;
      return typeof detail === "string" ? detail : JSON.stringify(detail);
    }
  } catch {
    // Not JSON: the plain text is already the reason.
  }
  return text.slice(0, 500);
}
