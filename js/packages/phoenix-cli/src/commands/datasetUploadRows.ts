/**
 * Count the rows in a file before `px dataset upload` sends it, so an empty
 * file can be refused instead of silently creating an empty dataset, and so
 * progress output can say how much is being uploaded.
 *
 * Each counter mirrors how the Phoenix server reads that format, so the count
 * matches the number of examples the server would create.
 */

/**
 * Count the data rows in CSV text, not counting the header row.
 *
 * Mirrors Python's `csv.DictReader` with the default dialect, which the server
 * uses: a record ends at `\n`, `\r\n`, or `\r` outside a quoted field, quoted
 * fields may contain line breaks and `""` escapes, and blank lines after the
 * header are skipped. The first line is always the header, even when blank.
 */
export function countCsvDataRows(text: string): number {
  let dataRowCount = 0;
  let headerRead = false;
  let recordHasContent = false;
  let inQuotedField = false;
  let atFieldStart = true;
  const endRecord = () => {
    if (!headerRead) {
      headerRead = true;
    } else if (recordHasContent) {
      dataRowCount++;
    }
    recordHasContent = false;
    atFieldStart = true;
  };
  for (let index = 0; index < text.length; index++) {
    const char = text[index];
    if (inQuotedField) {
      recordHasContent = true;
      if (char === '"') {
        if (text[index + 1] === '"') {
          index++;
        } else {
          inQuotedField = false;
        }
      }
      continue;
    }
    if (char === "\n" || char === "\r") {
      if (char === "\r" && text[index + 1] === "\n") {
        index++;
      }
      endRecord();
      continue;
    }
    recordHasContent = true;
    if (char === '"' && atFieldStart) {
      inQuotedField = true;
      atFieldStart = false;
    } else {
      atFieldStart = char === ",";
    }
  }
  if (recordHasContent) {
    endRecord();
  }
  return dataRowCount;
}

/**
 * Code points that Python's `str.strip()` removes. These differ from what
 * JavaScript's `trim()` removes: Python keeps U+FEFF and strips U+0085 and
 * U+001C to U+001F.
 */
const PYTHON_WHITESPACE_CODE_POINTS = new Set([
  0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x1c, 0x1d, 0x1e, 0x1f, 0x20, 0x85, 0xa0,
  0x1680, 0x2000, 0x2001, 0x2002, 0x2003, 0x2004, 0x2005, 0x2006, 0x2007,
  0x2008, 0x2009, 0x200a, 0x2028, 0x2029, 0x202f, 0x205f, 0x3000,
]);

/** Whether a line is blank after Python's `str.strip()`. */
function isBlankForPython(line: string): boolean {
  for (const char of line) {
    if (!PYTHON_WHITESPACE_CODE_POINTS.has(char.codePointAt(0) ?? 0)) {
      return false;
    }
  }
  return true;
}

/**
 * Count the rows in JSONL text.
 *
 * Mirrors the server, which drops one leading byte order mark, splits on `\n`
 * only (JSON strings may hold other line separators unescaped), and skips
 * lines that are blank after Python's `str.strip()`.
 */
export function countJsonlRows(text: string): number {
  return text
    .replace(/^\uFEFF/, "")
    .split("\n")
    .filter((line) => !isBlankForPython(line)).length;
}

/** Arrow IPC message header type for a record batch (`MessageHeader.RecordBatch`). */
const ARROW_MESSAGE_HEADER_RECORD_BATCH = 3;

/** Marks the start of each message in the current Arrow IPC stream format. */
const ARROW_CONTINUATION_MARKER = 0xffffffff;

/**
 * Read field `fieldIndex` of the flatbuffer table at `tablePosition`, returning
 * the absolute position of its value, or undefined when the field is absent.
 */
function getFlatbufferFieldPosition({
  view,
  tablePosition,
  fieldIndex,
}: {
  view: DataView;
  tablePosition: number;
  fieldIndex: number;
}): number | undefined {
  const vtablePosition = tablePosition - view.getInt32(tablePosition, true);
  const vtableSize = view.getUint16(vtablePosition, true);
  const entryOffset = 4 + 2 * fieldIndex;
  if (entryOffset + 2 > vtableSize) {
    return undefined;
  }
  const fieldOffset = view.getUint16(vtablePosition + entryOffset, true);
  return fieldOffset === 0 ? undefined : tablePosition + fieldOffset;
}

/**
 * Count the rows in an Arrow IPC stream by adding up the `length` of each
 * record batch message, without decoding any column data.
 *
 * Handles both the current stream framing (each message prefixed by a
 * continuation marker) and the legacy framing without it. Returns undefined
 * when the bytes are not a well-formed stream, so the caller can leave
 * validation to the server instead of refusing a file it cannot read.
 */
export function countArrowStreamRows(bytes: Uint8Array): number | undefined {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let position = 0;
  let rowCount = 0;
  let sawMessage = false;
  try {
    while (position + 4 <= bytes.byteLength) {
      let metadataLength = view.getInt32(position, true);
      position += 4;
      if (metadataLength === (ARROW_CONTINUATION_MARKER | 0)) {
        if (position + 4 > bytes.byteLength) {
          return undefined;
        }
        metadataLength = view.getInt32(position, true);
        position += 4;
      }
      if (metadataLength === 0) {
        // End-of-stream marker.
        return sawMessage ? rowCount : undefined;
      }
      if (metadataLength < 0 || position + metadataLength > bytes.byteLength) {
        return undefined;
      }
      const messagePosition = position + view.getUint32(position, true);
      const headerTypePosition = getFlatbufferFieldPosition({
        view,
        tablePosition: messagePosition,
        fieldIndex: 1,
      });
      const headerPosition = getFlatbufferFieldPosition({
        view,
        tablePosition: messagePosition,
        fieldIndex: 2,
      });
      const bodyLengthPosition = getFlatbufferFieldPosition({
        view,
        tablePosition: messagePosition,
        fieldIndex: 3,
      });
      const headerType =
        headerTypePosition === undefined
          ? 0
          : view.getUint8(headerTypePosition);
      const bodyLength =
        bodyLengthPosition === undefined
          ? 0
          : Number(view.getBigInt64(bodyLengthPosition, true));
      if (
        headerType === ARROW_MESSAGE_HEADER_RECORD_BATCH &&
        headerPosition !== undefined
      ) {
        const recordBatchPosition =
          headerPosition + view.getUint32(headerPosition, true);
        const lengthPosition = getFlatbufferFieldPosition({
          view,
          tablePosition: recordBatchPosition,
          fieldIndex: 0,
        });
        if (lengthPosition !== undefined) {
          rowCount += Number(view.getBigInt64(lengthPosition, true));
        }
      }
      sawMessage = true;
      position += metadataLength + bodyLength;
    }
  } catch {
    // A truncated or corrupt buffer reads out of bounds.
    return undefined;
  }
  // The stream ended without an end-of-stream marker, which writers may omit.
  return sawMessage && position === bytes.byteLength ? rowCount : undefined;
}

/**
 * Format a byte count for progress output, such as `512 B`, `4.2 KB`, or
 * `13.1 MB`.
 */
export function formatFileSize(byteCount: number): string {
  const units = ["KB", "MB", "GB"];
  if (byteCount < 1024) {
    return `${byteCount} B`;
  }
  let size = byteCount / 1024;
  let unitIndex = 0;
  while (size >= 1024 && unitIndex < units.length - 1) {
    size /= 1024;
    unitIndex++;
  }
  return `${size.toFixed(1)} ${units[unitIndex]}`;
}
