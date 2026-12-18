import * as fs from "fs";
import * as path from "path";
import {
  type componentsV1,
  HttpError,
  type PhoenixClient,
} from "@arizeai/phoenix-client";
import { Command } from "commander";

import { createPhoenixClient, resolveDatasetId } from "../client";
import {
  getConfigErrorMessage,
  resolveConfig,
  validateConfig,
} from "../config";
import { assertDeletesEnabled, confirmOrExit } from "../confirm";
import {
  AuthRequiredError,
  ExitCode,
  getExitCodeForError,
  InvalidArgumentError,
} from "../exitCodes";
import { writeError, writeOutput, writeProgress } from "../io";
import { collectString } from "../optionParsers";
import { createDatasetEvaluatorCommand } from "./datasetEvaluator";
import {
  describeRequestError,
  outputPathProblem,
  writeExport,
} from "../rawExport";
import {
  countArrowStreamRows,
  countCsvDataRows,
  countJsonlRows,
  formatFileSize,
} from "./datasetUploadRows";
import {
  type DatasetExamplesData,
  formatDatasetExamplesOutput,
  formatDatasetUploadOutput,
  type OutputFormat,
} from "./formatDataset";
import { formatDatasetsOutput } from "./formatDatasets";
import type { CommonOptions, DeleteOptions } from "./options";

type Dataset = componentsV1["schemas"]["Dataset"];
type UploadDatasetResult = componentsV1["schemas"]["UploadDatasetData"];

/**
 * Options for `px dataset get <dataset-identifier>`. Without `--version`,
 * fetches examples from the latest version of the dataset.
 */
interface DatasetGetOptions extends CommonOptions<OutputFormat> {
  /**
   * `--file <path>`: Save output to file instead of stdout. When set, output
   * is always written as JSON regardless of `--format`.
   *
   * @example "./examples.json"
   */
  file?: string;
  /**
   * `--split <name>`: Filter examples by split name. Repeatable to include
   * multiple splits. Defaults to no filter (all splits).
   *
   * @example ["train"]
   */
  split?: string[];
  /**
   * `--version <id>`: Fetch examples from a specific dataset version instead
   * of the latest.
   *
   * @example "RGF0YXNldFZlcnNpb246MQ=="
   */
  version?: string;
}

/**
 * Options for `px dataset list`.
 */
interface DatasetListOptions extends CommonOptions<OutputFormat> {
  /**
   * `--limit <number>`: Maximum number of datasets to fetch. Defaults to 100.
   *
   * @example 50
   */
  limit?: number;
}

const UPLOAD_FILE_FORMATS = ["csv", "jsonl", "json", "arrow"] as const;

type UploadFileFormat = (typeof UPLOAD_FILE_FORMATS)[number];

/**
 * Content type the upload endpoint expects for each file format. JSON files
 * are converted to JSONL before upload, so they share its content type.
 */
const UPLOAD_CONTENT_TYPES: Record<UploadFileFormat, string> = {
  csv: "text/csv",
  jsonl: "application/jsonl",
  json: "application/jsonl",
  arrow: "application/x-pandas-pyarrow",
};

/**
 * Arrow IPC files start with these bytes; IPC streams, the only Arrow
 * format the upload endpoint reads, do not.
 */
const ARROW_IPC_FILE_MAGIC = "ARROW1";

/**
 * Options for `px dataset upload <file>`.
 */
interface DatasetUploadOptions extends CommonOptions<OutputFormat> {
  /**
   * `--name <name>`: Name of the dataset to create, or to append to with
   * `--append`.
   *
   * @example "support-questions"
   */
  name: string;
  /**
   * `--input-keys <column>`: Columns that make up each example's input.
   * Repeat the flag for each column.
   *
   * @example ["question", "context"]
   */
  inputKeys: string[];
  /**
   * `--output-keys <column>`: Columns that make up each example's
   * expected output. Repeat the flag for each column.
   *
   * @example ["answer"]
   */
  outputKeys?: string[];
  /**
   * `--metadata-keys <column>`: Columns stored as each example's
   * metadata. Repeat the flag for each column.
   *
   * @example ["source", "difficulty"]
   */
  metadataKeys?: string[];
  /**
   * `--split-key <column>`: Column whose values are each example's split
   * name or a JSON list of split names.
   *
   * @example "split"
   */
  splitKey?: string;
  /**
   * `--file-format <format>`: Format of the file — `csv`, `jsonl`, `json`, or
   * `arrow` — overriding detection from its extension.
   *
   * @example "jsonl"
   */
  fileFormat?: string;
  /**
   * `--append`: Add the examples to the dataset named by `--name`, creating
   * it if needed. Rows identical to examples already in the dataset are
   * skipped. Without it, the upload fails if the name is taken.
   *
   * @example true
   */
  append?: boolean;
}

function isUploadFileFormat(value: string): value is UploadFileFormat {
  return (UPLOAD_FILE_FORMATS as readonly string[]).includes(value);
}

/**
 * Resolve the upload file format from `--file-format`, falling back to the
 * file extension.
 * @param params.filePath - path of the file being uploaded
 * @param params.formatOverride - value of `--file-format`, if passed
 */
function resolveUploadFileFormat({
  filePath,
  formatOverride,
}: {
  filePath: string;
  formatOverride?: string;
}): UploadFileFormat {
  const candidateFormat = (
    formatOverride ?? path.extname(filePath).slice(1)
  ).toLowerCase();
  if (isUploadFileFormat(candidateFormat)) {
    return candidateFormat;
  }
  const supportedFormats = UPLOAD_FILE_FORMATS.join(", ");
  throw new InvalidArgumentError(
    formatOverride === undefined
      ? `Cannot detect the format of ${filePath} from its extension. Use --file-format with one of: ${supportedFormats}`
      : `Unsupported --file-format "${formatOverride}". Use one of: ${supportedFormats}`
  );
}

function isRowObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/**
 * Convert a JSON file holding an array of row objects to JSONL, the line
 * format the upload endpoint accepts.
 * @returns the JSONL content and the number of rows it holds
 */
function convertJsonRowsToJsonl(fileContent: string): {
  content: string;
  rowCount: number;
} {
  let parsedContent: unknown;
  try {
    // JSON.parse rejects a leading byte order mark.
    parsedContent = JSON.parse(fileContent.replace(/^\uFEFF/, ""));
  } catch (error) {
    throw new InvalidArgumentError(
      `Invalid JSON: ${error instanceof Error ? error.message : String(error)}`
    );
  }
  if (!Array.isArray(parsedContent) || !parsedContent.every(isRowObject)) {
    throw new InvalidArgumentError(
      "A .json file must contain an array of row objects"
    );
  }
  return {
    content: parsedContent.map((row) => JSON.stringify(row)).join("\n"),
    rowCount: parsedContent.length,
  };
}

/**
 * Count the rows the server will read from an upload file, or undefined when
 * the file cannot be read here (a malformed Arrow stream), in which case the
 * server validates it.
 * @param params.fileFormat - resolved format of the file
 * @param params.fileBytes - the file's contents as read from disk
 * @param params.jsonRowCount - row count of a converted .json file
 */
function countUploadRows({
  fileFormat,
  fileBytes,
  jsonRowCount,
}: {
  fileFormat: UploadFileFormat;
  fileBytes: Buffer;
  jsonRowCount?: number;
}): number | undefined {
  if (fileFormat === "csv") {
    return countCsvDataRows(fileBytes.toString("utf-8"));
  }
  if (fileFormat === "jsonl") {
    return countJsonlRows(fileBytes.toString("utf-8"));
  }
  if (fileFormat === "json") {
    return jsonRowCount;
  }
  return countArrowStreamRows(fileBytes);
}

/**
 * A file read from disk and checked, ready to upload.
 */
interface UploadFile {
  fileFormat: UploadFileFormat;
  /** Size of the file on disk, in bytes. */
  byteLength: number;
  /** What is sent: the file's bytes, or JSONL converted from a .json file. */
  content: Buffer<ArrayBuffer> | string;
  /** Rows the server will read, or undefined when it can't be counted here. */
  rowCount: number | undefined;
}

/**
 * Read an upload file and reject, before any request, a file the server would
 * refuse or one with no rows to upload.
 * @param params.filePath - path of the file to upload
 * @param params.formatOverride - value of `--file-format`, if passed
 */
function readUploadFile({
  filePath,
  formatOverride,
}: {
  filePath: string;
  formatOverride?: string;
}): UploadFile {
  const fileStats = fs.statSync(filePath, { throwIfNoEntry: false });
  if (!fileStats) {
    throw new InvalidArgumentError(`File not found: ${filePath}`);
  }
  if (!fileStats.isFile()) {
    throw new InvalidArgumentError(`Not a file: ${filePath}`);
  }
  const fileFormat = resolveUploadFileFormat({ filePath, formatOverride });
  const fileBytes = fs.readFileSync(filePath);
  const isArrowIpcFile =
    fileFormat === "arrow" &&
    fileBytes.subarray(0, ARROW_IPC_FILE_MAGIC.length).toString("latin1") ===
      ARROW_IPC_FILE_MAGIC;
  if (isArrowIpcFile) {
    throw new InvalidArgumentError(
      `${filePath} is in the Arrow IPC file format, but the upload endpoint reads the Arrow IPC stream format. Write it with pyarrow.ipc.new_stream instead.`
    );
  }
  const convertedJson =
    fileFormat === "json"
      ? convertJsonRowsToJsonl(fileBytes.toString("utf-8"))
      : undefined;
  const rowCount = countUploadRows({
    fileFormat,
    fileBytes,
    jsonRowCount: convertedJson?.rowCount,
  });
  if (rowCount === 0) {
    // Uploading anyway would create an empty dataset, or leave an existing one
    // unchanged, and exit 0, which hides a truncated or mistyped file.
    const headerHint =
      fileFormat === "csv" ? " (a header alone is not a row)" : "";
    throw new InvalidArgumentError(
      `${filePath} has no rows to upload${headerHint}`
    );
  }
  return {
    fileFormat,
    byteLength: fileBytes.byteLength,
    content: convertedJson?.content ?? fileBytes,
    rowCount,
  };
}

/**
 * Describe an upload file for progress output, such as
 * `csv, 50,000 rows, 13.1 MB`.
 */
function describeUploadFile(file: UploadFile): string {
  const rowDescription =
    file.rowCount === undefined
      ? []
      : [
          `${file.rowCount.toLocaleString("en-US")} ${file.rowCount === 1 ? "row" : "rows"}`,
        ];
  return [file.fileFormat, ...rowDescription, formatFileSize(file.byteLength)]
    .filter(Boolean)
    .join(", ");
}

/**
 * Build the multipart body for `POST /v1/datasets/upload`.
 */
function buildUploadFormData({
  filePath,
  file,
  options,
}: {
  filePath: string;
  file: UploadFile;
  options: DatasetUploadOptions;
}): FormData {
  const formData = new FormData();
  formData.append(
    "file",
    new Blob([file.content], { type: UPLOAD_CONTENT_TYPES[file.fileFormat] }),
    path.basename(filePath)
  );
  formData.append("action", options.append ? "append" : "create");
  formData.append("name", options.name);
  options.inputKeys.forEach((key) => formData.append("input_keys[]", key));
  options.outputKeys?.forEach((key) => formData.append("output_keys[]", key));
  options.metadataKeys?.forEach((key) =>
    formData.append("metadata_keys[]", key)
  );
  if (options.splitKey) {
    formData.append("split_key", options.splitKey);
  }
  return formData;
}

/**
 * Turn a failed upload request into an error with an actionable message and
 * the right exit code.
 */
async function toUploadError(error: unknown): Promise<Error> {
  if (!(error instanceof HttpError)) {
    return error instanceof Error ? error : new Error(String(error));
  }
  // The server explains rejected uploads (a taken name, an unknown column) in
  // a plain-text body; the status line alone isn't actionable.
  const errorDetail =
    (await error.response.text().catch(() => "")).trim() || error.message;
  if (error.status === 401 || error.status === 403) {
    return new AuthRequiredError(errorDetail);
  }
  if (error.status === 409) {
    return new InvalidArgumentError(
      `${errorDetail} Pass --append to add to it, or choose another --name.`
    );
  }
  if (error.status === 422) {
    return new InvalidArgumentError(errorDetail);
  }
  return new Error(errorDetail);
}

/**
 * Explain an append that changed nothing. The server skips rows identical to
 * examples already in the dataset, so appending an unchanged file creates no
 * examples and keeps the same version, which otherwise looks like a failure.
 */
function getUnchangedAppendNote({
  options,
  result,
}: {
  options: DatasetUploadOptions;
  result: UploadDatasetResult;
}): string | undefined {
  const changedNothing =
    result.num_created_examples === 0 &&
    result.num_updated_examples === 0 &&
    result.num_deleted_examples === 0;
  if (!options.append || !changedNothing) {
    return undefined;
  }
  return `No new examples: every row is already in dataset ${options.name}, so it was not changed.`;
}

/**
 * Export formats accepted by `px dataset export`, each backed by a dedicated
 * server endpoint.
 */
const DATASET_EXPORT_FORMATS = [
  "csv",
  "jsonl",
  "openai-evals",
  "openai-ft",
] as const;

type DatasetExportFormat = (typeof DATASET_EXPORT_FORMATS)[number];

/**
 * Options for `px dataset export <dataset-identifier>`.
 */
interface DatasetExportOptions extends CommonOptions<DatasetExportFormat> {
  /**
   * `--output <path>`: Write the export to a file instead of stdout.
   *
   * @example "./dataset.jsonl"
   */
  output?: string;
  /**
   * `--version <id>`: Export a specific dataset version instead of the latest.
   *
   * @example "RGF0YXNldFZlcnNpb246MQ=="
   */
  version?: string;
}

/**
 * Fetch all datasets from Phoenix
 */
async function fetchDatasets(
  client: PhoenixClient,
  options: { limit?: number } = {}
): Promise<Dataset[]> {
  const allDatasets: Dataset[] = [];
  let cursor: string | undefined;
  const pageLimit = options.limit || 100;

  do {
    const response = await client.GET("/v1/datasets", {
      params: {
        query: {
          cursor,
          limit: pageLimit,
        },
      },
    });

    if (response.error || !response.data) {
      throw new Error(`Failed to fetch datasets: ${response.error}`);
    }

    allDatasets.push(...response.data.data);
    cursor = response.data.next_cursor || undefined;

    if (options.limit && allDatasets.length >= options.limit) {
      break;
    }
  } while (cursor);

  return allDatasets;
}

/**
 * Fetch dataset examples from Phoenix
 */
async function fetchDatasetExamples(
  client: PhoenixClient,
  datasetId: string,
  options: {
    versionId?: string;
    splits?: string[];
  } = {}
): Promise<DatasetExamplesData> {
  const response = await client.GET("/v1/datasets/{id}/examples", {
    params: {
      path: {
        id: datasetId,
      },
      query: {
        version_id: options.versionId,
        split: options.splits,
      },
    },
  });

  if (response.error || !response.data) {
    throw new Error(`Failed to fetch dataset examples: ${response.error}`);
  }

  return response.data.data;
}

/**
 * Fetch dataset metadata for display name
 */
async function fetchDatasetName(
  client: PhoenixClient,
  datasetId: string
): Promise<string | undefined> {
  try {
    const response = await client.GET("/v1/datasets/{id}", {
      params: {
        path: {
          id: datasetId,
        },
      },
    });

    if (response.error || !response.data) {
      return undefined;
    }

    return response.data.data.name;
  } catch {
    return undefined;
  }
}

/**
 * Validate and normalize the `--format` flag for `dataset export`.
 *
 * Defaults to `"jsonl"` when unset, lower-cases and trims the input, and throws
 * a clear error for anything outside the supported set so the handler can turn
 * it into an INVALID_ARGUMENT exit instead of a confusing downstream failure.
 */
function normalizeDatasetExportFormat(
  format: string | undefined
): DatasetExportFormat {
  const normalized = (format ?? "jsonl").trim().toLowerCase();
  if ((DATASET_EXPORT_FORMATS as readonly string[]).includes(normalized)) {
    return normalized as DatasetExportFormat;
  }
  throw new Error(
    `Invalid --format "${format}". Supported formats: ${DATASET_EXPORT_FORMATS.join(", ")}.`
  );
}

/**
 * Download a dataset's examples as text in the requested format.
 *
 * Each format maps to a dedicated endpoint; the typed `client.GET` calls are
 * kept per path so the generated OpenAPI types still narrow. A non-2xx response
 * never returns here: the client throws `HttpError`, which the handler reports.
 */
async function downloadDataset(
  client: PhoenixClient,
  datasetId: string,
  format: DatasetExportFormat,
  versionId?: string
): Promise<string> {
  const path = { id: datasetId };
  const query = { version_id: versionId };
  let response;
  switch (format) {
    case "csv":
      response = await client.GET("/v1/datasets/{id}/csv", {
        params: { path, query },
        parseAs: "text",
      });
      break;
    case "openai-evals":
      response = await client.GET("/v1/datasets/{id}/jsonl/openai_evals", {
        params: { path, query },
        parseAs: "text",
      });
      break;
    case "openai-ft":
      response = await client.GET("/v1/datasets/{id}/jsonl/openai_ft", {
        params: { path, query },
        parseAs: "text",
      });
      break;
    case "jsonl":
    default:
      response = await client.GET("/v1/datasets/{id}/jsonl", {
        params: { path, query },
        parseAs: "text",
      });
      break;
  }

  // An empty dataset or version returns 200 with an empty body, which openapi-fetch
  // reports as `data: undefined`. That is a successful empty export, not a failure.
  return response.data ?? "";
}

const MAX_VERSION_PAGES = 100;

/**
 * Whether `versionId` is certainly not one of the dataset's versions. The export
 * endpoints do not check it and return an empty file, which would read as an empty
 * dataset. Paging stops at a cap or a repeated cursor, so a list that never ends cannot
 * hang the command; when the check is cut short, the export goes ahead.
 */
async function datasetLacksVersion(
  client: PhoenixClient,
  datasetId: string,
  versionId: string
): Promise<boolean> {
  const seen = new Set<string>();
  let cursor: string | undefined;
  for (let page = 0; page < MAX_VERSION_PAGES; page += 1) {
    const response = await client.GET("/v1/datasets/{id}/versions", {
      params: { path: { id: datasetId }, query: { cursor, limit: 1000 } },
    });
    const body = response.data;
    if (!body) {
      return false;
    }
    if (body.data.some((version) => version.version_id === versionId)) {
      return false;
    }
    const next = body.next_cursor;
    if (!next) {
      return true;
    }
    if (seen.has(next)) {
      return false;
    }
    seen.add(next);
    cursor = next;
  }
  return false;
}

/**
 * Dataset command handler
 */
async function datasetHandler(
  datasetIdentifier: string,
  options: DatasetGetOptions
): Promise<void> {
  try {
    const userSpecifiedFormat =
      process.argv.includes("--format") ||
      process.argv.some((arg) => arg.startsWith("--format="));

    // Resolve configuration
    const config = resolveConfig({
      cliOptions: {
        endpoint: options.endpoint,
        apiKey: options.apiKey,
      },
    });

    // Validate that we have endpoint
    const validation = validateConfig({ config, projectRequired: false });
    if (!validation.valid) {
      writeError({
        message: getConfigErrorMessage({ errors: validation.errors }),
      });
      process.exit(ExitCode.INVALID_ARGUMENT);
    }

    // Create client
    const client = createPhoenixClient({ config });

    writeProgress({
      message: `Resolving dataset: ${datasetIdentifier}`,
      noProgress: !options.progress,
    });

    // Resolve dataset ID
    const datasetId = await resolveDatasetId({
      client,
      datasetIdentifier,
    });

    // Fetch dataset name for display
    const datasetName = await fetchDatasetName(client, datasetId);

    writeProgress({
      message: `Fetching examples from dataset ${datasetName || datasetId}...`,
      noProgress: !options.progress,
    });

    // Fetch dataset examples
    const data = await fetchDatasetExamples(client, datasetId, {
      versionId: options.version,
      splits: options.split,
    });

    writeProgress({
      message: `Found ${data.examples.length} example(s)`,
      noProgress: !options.progress,
    });

    // Determine output format
    const outputFormat: OutputFormat = options.file
      ? "json"
      : options.format || "pretty";

    if (options.file && userSpecifiedFormat && options.format !== "json") {
      writeError({
        message: `Warning: --format is ignored when writing to a file; writing JSON to ${options.file}`,
      });
    }

    // Format output
    const output = formatDatasetExamplesOutput({
      data,
      datasetName,
      format: outputFormat,
    });

    if (options.file) {
      fs.writeFileSync(options.file, output, "utf-8");
      writeProgress({
        message: `Wrote dataset to ${options.file}`,
        noProgress: !options.progress,
      });
    } else {
      writeOutput({ message: output });
    }
  } catch (error) {
    writeError({
      message: `Error fetching dataset: ${error instanceof Error ? error.message : String(error)}`,
    });
    process.exit(getExitCodeForError(error));
  }
}

/**
 * Handler for `dataset export`
 */
async function datasetExportHandler(
  datasetIdentifier: string,
  options: DatasetExportOptions
): Promise<void> {
  let format: DatasetExportFormat;
  try {
    format = normalizeDatasetExportFormat(options.format);
  } catch (error) {
    writeError({
      message: error instanceof Error ? error.message : String(error),
    });
    process.exit(ExitCode.INVALID_ARGUMENT);
  }

  const outputProblem = outputPathProblem(options.output);
  if (outputProblem) {
    writeError({ message: outputProblem });
    process.exit(ExitCode.INVALID_ARGUMENT);
  }

  try {
    const config = resolveConfig({
      cliOptions: {
        endpoint: options.endpoint,
        apiKey: options.apiKey,
      },
    });

    const validation = validateConfig({ config, projectRequired: false });
    if (!validation.valid) {
      writeError({
        message: getConfigErrorMessage({ errors: validation.errors }),
      });
      process.exit(ExitCode.INVALID_ARGUMENT);
    }

    const client = createPhoenixClient({ config });

    writeProgress({
      message: `Resolving dataset: ${datasetIdentifier}`,
      noProgress: !options.progress,
    });

    const datasetId = await resolveDatasetId({ client, datasetIdentifier });

    if (
      options.version &&
      (await datasetLacksVersion(client, datasetId, options.version))
    ) {
      throw new Error(
        `Version "${options.version}" not found in dataset "${datasetIdentifier}"`
      );
    }

    writeProgress({
      message: `Exporting dataset ${datasetIdentifier} as ${format}...`,
      noProgress: !options.progress,
    });

    const data = await downloadDataset(
      client,
      datasetId,
      format,
      options.version
    );

    // The body is written exactly as the server returned it, so a stdout
    // redirect and `--output` produce the same file.
    if (writeExport({ data, output: options.output }) === "file") {
      writeProgress({
        message: `Wrote dataset ${datasetIdentifier} to ${options.output}`,
        noProgress: !options.progress,
      });
    }
  } catch (error) {
    writeError({
      message: `Error exporting dataset: ${await describeRequestError(error)}`,
    });
    process.exit(getExitCodeForError(error));
  }
}

/**
 * Handler for `dataset list`
 */
async function datasetListHandler(options: DatasetListOptions): Promise<void> {
  try {
    const config = resolveConfig({
      cliOptions: {
        endpoint: options.endpoint,
        apiKey: options.apiKey,
      },
    });

    const validation = validateConfig({ config, projectRequired: false });
    if (!validation.valid) {
      writeError({
        message: getConfigErrorMessage({ errors: validation.errors }),
      });
      process.exit(ExitCode.INVALID_ARGUMENT);
    }

    const client = createPhoenixClient({ config });

    writeProgress({
      message: "Fetching datasets...",
      noProgress: !options.progress,
    });

    const datasets = await fetchDatasets(client, {
      limit: options.limit,
    });

    writeProgress({
      message: `Found ${datasets.length} dataset(s)`,
      noProgress: !options.progress,
    });

    const output = formatDatasetsOutput({
      datasets,
      format: options.format,
    });
    writeOutput({ message: output });
  } catch (error) {
    writeError({
      message: `Error fetching datasets: ${error instanceof Error ? error.message : String(error)}`,
    });
    process.exit(getExitCodeForError(error));
  }
}

/**
 * Handler for `dataset delete`
 */
async function datasetDeleteHandler(
  datasetIdentifier: string,
  options: DeleteOptions
): Promise<void> {
  try {
    assertDeletesEnabled();

    const config = resolveConfig({
      cliOptions: {
        endpoint: options.endpoint,
        apiKey: options.apiKey,
      },
    });

    const validation = validateConfig({ config, projectRequired: false });
    if (!validation.valid) {
      writeError({
        message: getConfigErrorMessage({ errors: validation.errors }),
      });
      process.exit(ExitCode.INVALID_ARGUMENT);
    }

    const client = createPhoenixClient({ config });

    writeProgress({
      message: `Resolving dataset: ${datasetIdentifier}`,
      noProgress: !options.progress,
    });

    const datasetId = await resolveDatasetId({ client, datasetIdentifier });

    await confirmOrExit({
      message: `Delete dataset ${datasetIdentifier}? This cannot be undone.`,
      yes: options.yes,
    });

    const response = await client.DELETE("/v1/datasets/{id}", {
      params: {
        path: {
          id: datasetId,
        },
      },
    });

    if (response.error) {
      throw new Error(`Failed to delete dataset: ${response.error}`);
    }

    writeProgress({
      message: `Deleted dataset ${datasetIdentifier}`,
      noProgress: !options.progress,
    });
  } catch (error) {
    writeError({
      message: `Error deleting dataset: ${error instanceof Error ? error.message : String(error)}`,
    });
    process.exit(getExitCodeForError(error));
  }
}

/**
 * Handler for `dataset upload`
 */
async function datasetUploadHandler(
  filePath: string,
  options: DatasetUploadOptions
): Promise<void> {
  try {
    const config = resolveConfig({
      cliOptions: {
        endpoint: options.endpoint,
        apiKey: options.apiKey,
      },
    });

    const validation = validateConfig({ config, projectRequired: false });
    if (!validation.valid) {
      writeError({
        message: getConfigErrorMessage({ errors: validation.errors }),
      });
      process.exit(ExitCode.INVALID_ARGUMENT);
    }

    const file = readUploadFile({
      filePath,
      formatOverride: options.fileFormat,
    });
    const formData = buildUploadFormData({ filePath, file, options });
    const client = createPhoenixClient({ config });

    writeProgress({
      message: `Uploading ${filePath} (${describeUploadFile(file)}) to dataset ${options.name}...`,
      noProgress: !options.progress,
    });
    const uploadStartTime = Date.now();
    const response = await client
      .POST("/v1/datasets/upload", {
        params: { query: { sync: true } },
        // FormData doesn't match the typed body shape; bodySerializer is what actually gets sent.
        body: formData as never,
        bodySerializer: () => formData,
      })
      .catch(async (error: unknown) => {
        throw await toUploadError(error);
      });
    if (!response.data) {
      throw new Error("The server returned no upload result");
    }
    writeProgress({
      message: `Uploaded in ${((Date.now() - uploadStartTime) / 1000).toFixed(1)}s`,
      noProgress: !options.progress,
    });

    const result = response.data.data;
    const unchangedNote = getUnchangedAppendNote({ options, result });
    writeOutput({
      message: formatDatasetUploadOutput({
        data: result,
        datasetName: options.name,
        format: options.format,
        note: unchangedNote,
      }),
    });
    if (unchangedNote && (options.format ?? "pretty") !== "pretty") {
      // JSON output stays machine-readable, so the note goes to stderr.
      writeProgress({ message: unchangedNote, noProgress: !options.progress });
    }
  } catch (error) {
    writeError({
      message: `Error uploading dataset: ${error instanceof Error ? error.message : String(error)}`,
    });
    process.exit(getExitCodeForError(error));
  }
}

/**
 * Create the `dataset get` command
 */
export function createDatasetGetCommand(): Command {
  return new Command("get")
    .description("Fetch examples from a dataset")
    .argument("<dataset-identifier>", "Dataset name or ID")
    .option("--endpoint <url>", "Phoenix API endpoint")
    .option("--api-key <key>", "Phoenix API key for authentication")
    .option(
      "--format <format>",
      "Output format: pretty, json, or raw",
      "pretty"
    )
    .option("--no-progress", "Disable progress indicators")
    .option("--file <path>", "Save output to file instead of stdout")
    .option(
      "--split <name>",
      "Filter by split name (can be used multiple times)",
      collectString,
      []
    )
    .option(
      "--version <id>",
      "Fetch from a specific dataset version (discover IDs with px dataset-versions list)"
    )
    .action(datasetHandler);
}

export function createDatasetListCommand(): Command {
  return new Command("list")
    .description("List all available Phoenix datasets")
    .option("--endpoint <url>", "Phoenix API endpoint")
    .option("--api-key <key>", "Phoenix API key for authentication")
    .option(
      "--format <format>",
      "Output format: pretty, json, or raw",
      "pretty"
    )
    .option("--no-progress", "Disable progress indicators")
    .option("--limit <number>", "Maximum number of datasets to fetch", parseInt)
    .action(datasetListHandler);
}

/**
 * Create the `dataset export` command
 */
export function createDatasetExportCommand(): Command {
  return new Command("export")
    .description(
      "Export a dataset's examples in CSV, JSONL, OpenAI evals, or OpenAI fine-tuning format"
    )
    .argument("<dataset-identifier>", "Dataset name or ID")
    .option("--endpoint <url>", "Phoenix API endpoint")
    .option("--api-key <key>", "Phoenix API key for authentication")
    .option(
      "--format <format>",
      "Export format: csv, jsonl, openai-evals, or openai-ft",
      "jsonl"
    )
    .option(
      "--output <path>",
      "Write the export to a file instead of stdout (- for stdout)"
    )
    .option("--version <id>", "Export a specific dataset version")
    .option("--no-progress", "Disable progress indicators")
    .action(datasetExportHandler);
}

/**
 * Create the `dataset delete` command
 */
export function createDatasetDeleteCommand(): Command {
  return new Command("delete")
    .description("Delete a dataset")
    .argument("<dataset-identifier>", "Dataset name or ID")
    .option("--endpoint <url>", "Phoenix API endpoint")
    .option("--api-key <key>", "Phoenix API key for authentication")
    .option("-y, --yes", "Skip confirmation prompt")
    .option("--no-progress", "Disable progress indicators")
    .action(datasetDeleteHandler);
}

/**
 * Collect a repeatable column option. The flags take one value each, rather
 * than a variadic list, so a file path written after them is still read as
 * the `<file>` argument instead of as another column name.
 */
function collectColumn(
  value: string,
  previous: string[] | undefined
): string[] {
  return collectString(value, previous ?? []);
}

/**
 * Create the `dataset upload` command
 */
export function createDatasetUploadCommand(): Command {
  return new Command("upload")
    .description(
      "Create a dataset, or append to one, from a CSV, JSONL, JSON, or Arrow file"
    )
    .argument("<file>", "Path to the file to upload")
    .requiredOption("--name <name>", "Dataset name")
    .requiredOption(
      "--input-keys <column>",
      "Column to use as an example input (repeat for each column)",
      collectColumn
    )
    .option(
      "--output-keys <column>",
      "Column to use as an example output (repeat for each column)",
      collectColumn
    )
    .option(
      "--metadata-keys <column>",
      "Column to store as example metadata (repeat for each column)",
      collectColumn
    )
    .option(
      "--split-key <column>",
      "Column whose values are split names or JSON lists of split names"
    )
    .option(
      "--file-format <format>",
      "File format: csv, jsonl, json, or arrow (default: detected from the extension)"
    )
    .option(
      "--append",
      "Add to the dataset named by --name, creating it if needed; rows already in it are skipped"
    )
    .option("--endpoint <url>", "Phoenix API endpoint")
    .option("--api-key <key>", "Phoenix API key for authentication")
    .option(
      "--format <format>",
      "Output format: pretty, json, or raw",
      "pretty"
    )
    .option("--no-progress", "Disable progress indicators")
    .addHelpText(
      "after",
      [
        "",
        "A .json file must contain an array of row objects. An .arrow file must be",
        "an Arrow IPC stream. A file with no rows is refused. With --append, rows",
        "identical to examples already in the dataset are skipped.",
        "",
        "Examples:",
        "  px dataset upload examples.csv --name qa --input-keys question --input-keys context --output-keys answer",
        "  px dataset upload more.jsonl --name qa --input-keys question --output-keys answer --append",
        "  px dataset upload rows.txt --name qa --input-keys question --file-format jsonl --format raw --no-progress",
      ].join("\n")
    )
    .action(datasetUploadHandler);
}

/**
 * Create the `dataset` command with subcommands
 */
export function createDatasetCommand(): Command {
  const command = new Command("dataset");
  command.description("Manage Phoenix datasets");
  command.addCommand(createDatasetListCommand());
  command.addCommand(createDatasetGetCommand());
  command.addCommand(createDatasetExportCommand());
  command.addCommand(createDatasetUploadCommand());
  command.addCommand(createDatasetDeleteCommand());
  command.addCommand(createDatasetEvaluatorCommand());
  return command;
}
