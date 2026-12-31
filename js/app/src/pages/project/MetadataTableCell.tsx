import { MetadataLabel } from "@phoenix/pages/project/MetadataLabel";
import {
  makeMetadataTooltipFilterCondition,
  MetadataTooltip,
} from "@phoenix/pages/project/MetadataTooltip";
import { jsonStringToFlatObject } from "@phoenix/utils/jsonUtils";

type MetadataTableCellProps = {
  metadata: unknown;
  /**
   * Called with a filter DSL condition when the user presses the label or a "Match" button in the tooltip
   */
  onFilterConditionPressed: (condition: string) => void;
};

// Matches the server's metadata preview bound. Metadata at or above this
// length may be truncated and is rendered as a plain preview instead of being
// parsed as JSON.
const MAX_METADATA_CHARS = 10_000;

export const MetadataTableCell = ({
  metadata,
  onFilterConditionPressed,
}: MetadataTableCellProps) => {
  // Try to parse the metadata and stringify it. This is intended to work with
  // object metadata but will technically work for arrays as well.
  let parsedMetadata: Record<string, string | boolean | number> | null = null;
  let stringifiedMetadata: string | null = null;
  if (typeof metadata === "string") {
    if (metadata.length >= MAX_METADATA_CHARS) {
      stringifiedMetadata = `${metadata.slice(0, MAX_METADATA_CHARS - 3)}...`;
    } else {
      const parsed = jsonStringToFlatObject(metadata);
      // If metadata is empty, show nothing
      if (Object.keys(parsed).length > 0) {
        parsedMetadata = parsed;
        stringifiedMetadata = JSON.stringify(parsed);
      }
    }
  }

  if (!stringifiedMetadata) {
    return "--";
  }

  if (!parsedMetadata) {
    return <MetadataLabel metadata={stringifiedMetadata} />;
  }

  return (
    <div style={{ maxWidth: "100%" }}>
      <MetadataTooltip
        width="800px"
        metadata={parsedMetadata}
        onFilterConditionPressed={onFilterConditionPressed}
      >
        <MetadataLabel
          metadata={stringifiedMetadata}
          onClick={() => {
            // Use the first key-value pair for the default filter
            const [key, value] = Object.entries(parsedMetadata)[0];
            const filterCondition = makeMetadataTooltipFilterCondition(
              key,
              value
            );
            onFilterConditionPressed(filterCondition);
          }}
        />
      </MetadataTooltip>
    </div>
  );
};
