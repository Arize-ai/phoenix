import type {
  ColumnVisibilityState,
  RowSelectionState,
} from "@tanstack/react-table";
import { useTable } from "@tanstack/react-table";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { FRAGMENT_OWNER_KEY } from "relay-runtime";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ColumnDef, Row } from "@phoenix/components/table/tableFeatures";
import { appTableFeatures } from "@phoenix/components/table/tableFeatures";

import { ProjectTableRow } from "../ProjectTableRow";

type SpanRow = {
  id: string;
  name: string;
  kind: string;
  [FRAGMENT_OWNER_KEY]: { identifier: string };
};

/** How many times each row's name cell rendered, by row id. */
const nameCellRenders = new Map<string, number>();

const COLUMNS: ColumnDef<SpanRow>[] = [
  {
    id: "name",
    accessorKey: "name",
    cell: ({ row }) => {
      nameCellRenders.set(
        row.original.id,
        (nameCellRenders.get(row.original.id) ?? 0) + 1
      );
      return row.original.name;
    },
  },
  { id: "kind", accessorKey: "kind" },
];

function makeSpan(id: string, requestId = "request-1"): SpanRow {
  return {
    id,
    name: `span ${id}`,
    kind: "llm",
    [FRAGMENT_OWNER_KEY]: { identifier: requestId },
  };
}

function TestTable({
  data,
  rowSelection = {},
  columnVisibility = {},
  onRowClick,
}: {
  data: SpanRow[];
  rowSelection?: RowSelectionState;
  columnVisibility?: ColumnVisibilityState;
  onRowClick: (row: Row<SpanRow>) => void;
}) {
  const table = useTable({
    features: appTableFeatures,
    columns: COLUMNS,
    data,
    getRowId: (row) => row.id,
    enableRowSelection: true,
    state: { rowSelection, columnVisibility },
  });
  const visibleColumns = table.getVisibleLeafColumns();
  return (
    <table>
      <tbody>
        {table.getRowModel().rows.map((row) => (
          <ProjectTableRow
            key={row.id}
            row={row}
            visibleColumns={visibleColumns}
            isSelected={false}
            isChecked={row.getIsSelected()}
            isSomeChecked={row.getIsSomeSelected()}
            isExpanded={row.getIsExpanded()}
            onRowClick={onRowClick}
          />
        ))}
      </tbody>
    </table>
  );
}

describe("ProjectTableRow", () => {
  let container: HTMLDivElement;
  let root: Root;
  const onRowClick = vi.fn();

  function render(props: Omit<Parameters<typeof TestTable>[0], "onRowClick">) {
    act(() => {
      root.render(<TestTable {...props} onRowClick={onRowClick} />);
    });
  }

  /** Renders the table, then forgets the renders the first pass made. */
  function renderInitial(data: SpanRow[]) {
    render({ data });
    nameCellRenders.clear();
  }

  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
    nameCellRenders.clear();
    onRowClick.mockReset();
  });

  afterEach(() => {
    act(() => {
      root.unmount();
    });
    container.remove();
  });

  it("renders only the appended rows when the next page loads", () => {
    const loaded = [makeSpan("a"), makeSpan("b")];
    renderInitial(loaded);

    render({ data: [...loaded, makeSpan("c")] });

    expect(Object.fromEntries(nameCellRenders)).toEqual({ c: 1 });
  });

  it("renders no row again when a refetch returns the same spans", () => {
    renderInitial([makeSpan("a"), makeSpan("b")]);

    render({ data: [makeSpan("a", "request-2"), makeSpan("b", "request-2")] });

    expect(nameCellRenders.size).toBe(0);
  });

  it("renders a row again when a refetch changes its span", () => {
    renderInitial([makeSpan("a"), makeSpan("b")]);

    render({
      data: [makeSpan("a"), { ...makeSpan("b"), name: "renamed" }],
    });

    expect(Object.fromEntries(nameCellRenders)).toEqual({ b: 1 });
    expect(container.textContent).toContain("renamed");
  });

  it("renders only the row whose selection changed", () => {
    const data = [makeSpan("a"), makeSpan("b")];
    renderInitial(data);

    render({ data, rowSelection: { a: true } });

    expect(Object.fromEntries(nameCellRenders)).toEqual({ a: 1 });
  });

  it("renders every row when the visible columns change", () => {
    const data = [makeSpan("a"), makeSpan("b")];
    renderInitial(data);

    render({ data, columnVisibility: { kind: false } });

    expect(Object.fromEntries(nameCellRenders)).toEqual({ a: 1, b: 1 });
    expect(container.querySelectorAll("tr")[0]?.children).toHaveLength(1);
  });

  it("passes the clicked row to the row click handler", () => {
    renderInitial([makeSpan("a"), makeSpan("b")]);

    act(() => {
      (container.querySelectorAll("tr")[1] as HTMLElement).click();
    });

    expect(onRowClick).toHaveBeenCalledOnce();
    expect(onRowClick.mock.calls[0]?.[0].original.id).toBe("b");
  });
});
