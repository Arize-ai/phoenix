import type { SerializedStyles } from "@emotion/react";
import type { RowData } from "@tanstack/react-table";
import { flexRender } from "@tanstack/react-table";
import React from "react";

import { CHECKBOX_COLUMN_ID } from "@phoenix/components/table/constants";
import {
  getCommonPinningStyles,
  TABLE_DATA_CELL_CLASS,
} from "@phoenix/components/table/styles";
import type { Column, Row } from "@phoenix/components/table/tableFeatures";
import { isRelayDataEqual } from "@phoenix/utils/relayUtils";

type ProjectTableRowProps<TData extends RowData> = {
  row: Row<TData>;
  /**
   * The table's visible columns in display order. TanStack keeps the same
   * array while the column definitions, visibility and order are unchanged, so
   * a new array means the cells must render again.
   */
  visibleColumns: Column<TData>[];
  /** The row belongs to the trace open in the details view. */
  isSelected: boolean;
  /**
   * The row's selection and expansion state. Cells read it from the table, so
   * it is passed in only so that a change renders the row again.
   */
  isChecked: boolean;
  isSomeChecked: boolean;
  isExpanded: boolean;
  onRowClick: (row: Row<TData>) => void;
  isAdditionalRow?: boolean;
  rowCSS?: SerializedStyles;
};

function ProjectTableRowComponent<TData extends RowData>({
  row,
  isSelected,
  onRowClick,
  isAdditionalRow,
  rowCSS,
}: ProjectTableRowProps<TData>) {
  // TanStack keeps the same row when only its selection or the visible columns
  // change, which the compiler can't track, so the cells must be recomputed on
  // every render. `areRowPropsEqual` decides when the row renders.
  "use no memo";
  return (
    <tr
      onClick={() => onRowClick(row)}
      data-selected={isSelected}
      data-is-additional-row={isAdditionalRow}
      css={rowCSS}
    >
      {row.getVisibleCells().map((cell) => {
        const colSizeVar = `--col-${cell.column.id}-size`;
        return (
          <td
            key={cell.id}
            className={TABLE_DATA_CELL_CLASS}
            align={cell.column.columnDef.meta?.textAlign}
            style={{
              ...getCommonPinningStyles(cell.column),
              width: `calc(var(${colSizeVar}) * 1px)`,
              maxWidth: `calc(var(${colSizeVar}) * 1px)`,
              userSelect:
                cell.column.id === CHECKBOX_COLUMN_ID ? "none" : undefined,
            }}
          >
            {flexRender(cell.column.columnDef.cell, cell.getContext())}
          </td>
        );
      })}
    </tr>
  );
}

/**
 * Rows are rebuilt whenever the table's data changes: on every page loaded and
 * every live refetch. Comparing the row's data by content lets a row whose
 * span did not change skip rendering, so the cost of an update follows the
 * rows that changed rather than the rows loaded.
 */
function areRowPropsEqual<TData extends RowData>(
  prev: ProjectTableRowProps<TData>,
  next: ProjectTableRowProps<TData>
) {
  return (
    prev.visibleColumns === next.visibleColumns &&
    prev.isSelected === next.isSelected &&
    prev.isChecked === next.isChecked &&
    prev.isSomeChecked === next.isSomeChecked &&
    prev.isExpanded === next.isExpanded &&
    prev.onRowClick === next.onRowClick &&
    prev.isAdditionalRow === next.isAdditionalRow &&
    prev.rowCSS === next.rowCSS &&
    prev.row.id === next.row.id &&
    prev.row.depth === next.row.depth &&
    isRelayDataEqual(prev.row.original, next.row.original)
  );
}

/**
 * A data row of the project's spans and traces tables.
 */
export const ProjectTableRow = React.memo(
  ProjectTableRowComponent,
  areRowPropsEqual
) as typeof ProjectTableRowComponent;
