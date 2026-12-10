import * as fs from "fs";
import * as path from "path";
import { describe, expect, it } from "vitest";

import {
  countArrowStreamRows,
  countCsvDataRows,
  countJsonlRows,
  formatFileSize,
} from "../src/commands/datasetUploadRows";

function readFixture(fileName: string): Buffer {
  return fs.readFileSync(path.join(__dirname, "fixtures", fileName));
}

describe("countCsvDataRows", () => {
  it.each([
    { case: "an empty file", text: "", expected: 0 },
    { case: "a header alone", text: "question,answer", expected: 0 },
    { case: "a header and newline", text: "question,answer\n", expected: 0 },
    { case: "one row", text: "q,a\nWhat?,That\n", expected: 1 },
    {
      case: "a last row without a trailing newline",
      text: "q,a\nWhat?,That\nWhy?,Because",
      expected: 2,
    },
    { case: "CRLF line endings", text: "q,a\r\nx,y\r\nz,w\r\n", expected: 2 },
    { case: "CR line endings", text: "q,a\rx,y\rz,w", expected: 2 },
    {
      case: "blank lines between rows",
      text: "q,a\n\nx,y\n\n\nz,w\n\n",
      expected: 2,
    },
    {
      case: "a line break inside a quoted field",
      text: 'q,a\n"line one\nline two",y\n',
      expected: 1,
    },
    {
      case: "escaped quotes and commas inside a quoted field",
      text: 'q,a\n"say ""hi"", then go",y\n',
      expected: 1,
    },
    {
      case: "a quote in the middle of an unquoted field",
      text: 'q,a\nab"c,y\nd,e\n',
      expected: 2,
    },
    { case: "a row of empty fields", text: "q,a\n,\n", expected: 1 },
    {
      // Python's csv.DictReader takes the first line as the header even when
      // it is blank, as the server does.
      case: "a blank first line",
      text: "\nq,a\nx,y\n",
      expected: 2,
    },
  ])("counts $expected data rows in $case", ({ text, expected }) => {
    expect(countCsvDataRows(text)).toBe(expected);
  });
});

describe("countJsonlRows", () => {
  it.each([
    { case: "an empty file", text: "", expected: 0 },
    { case: "only blank lines", text: "\n \n\t\r\n", expected: 0 },
    { case: "two rows", text: '{"q":1}\n{"q":2}\n', expected: 2 },
    {
      case: "blank lines between rows",
      text: '{"q":1}\n\n  \n{"q":2}',
      expected: 2,
    },
    { case: "a leading byte order mark", text: '﻿{"q":1}\n', expected: 1 },
    {
      // The server splits on \n only, so U+2028 inside a string is not a break.
      case: "a U+2028 inside a JSON string",
      text: '{"q":"a b"}\n',
      expected: 1,
    },
  ])("counts $expected rows in $case", ({ text, expected }) => {
    expect(countJsonlRows(text)).toBe(expected);
  });
});

describe("countArrowStreamRows", () => {
  // Fixtures were written with pyarrow.ipc.new_stream and their row counts
  // checked with pyarrow.ipc.open_stream, the reader the server uses.
  it.each([
    { fileName: "upload-3-rows.arrow", expected: 3 },
    { fileName: "upload-3-rows-legacy.arrow", expected: 3 },
    { fileName: "upload-4-rows-dictionary.arrow", expected: 4 },
    { fileName: "upload-0-rows.arrow", expected: 0 },
  ])("counts $expected rows in $fileName", ({ fileName, expected }) => {
    expect(countArrowStreamRows(readFixture(fileName))).toBe(expected);
  });

  it("counts rows in a buffer that is a slice of a larger allocation", () => {
    const fixture = readFixture("upload-3-rows.arrow");
    const padded = Buffer.alloc(fixture.byteLength + 16);
    fixture.copy(padded, 8);
    expect(
      countArrowStreamRows(padded.subarray(8, 8 + fixture.byteLength))
    ).toBe(3);
  });

  it.each([
    { case: "an empty buffer", bytes: Buffer.alloc(0) },
    {
      case: "bytes that are not an Arrow stream",
      bytes: Buffer.from([0xff, 0xff, 0xff, 0xff, 0x00, 0x01]),
    },
    {
      case: "a stream cut off mid-message",
      bytes: readFixture("upload-3-rows.arrow").subarray(0, 300),
    },
  ])("returns undefined for $case", ({ bytes }) => {
    expect(countArrowStreamRows(bytes)).toBeUndefined();
  });
});

describe("formatFileSize", () => {
  it.each([
    { byteCount: 0, expected: "0 B" },
    { byteCount: 1023, expected: "1023 B" },
    { byteCount: 1024, expected: "1.0 KB" },
    { byteCount: 13_700_000, expected: "13.1 MB" },
    { byteCount: 3 * 1024 ** 3, expected: "3.0 GB" },
  ])("formats $byteCount bytes as $expected", ({ byteCount, expected }) => {
    expect(formatFileSize(byteCount)).toBe(expected);
  });
});
