import { css } from "@emotion/react";

import { Checkbox } from "@phoenix/components";
import type { ContentCapture } from "@phoenix/components/project/integrationSnippets";

const contentCaptureCheckboxesCSS = css`
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: var(--global-dimension-size-200);
`;

/**
 * Chooses which content a coding agent's traces record.
 */
export function ContentCaptureCheckboxes({
  contentCapture,
  onContentCaptureChange,
}: {
  contentCapture: ContentCapture;
  onContentCaptureChange: (contentCapture: ContentCapture) => void;
}) {
  return (
    <div
      role="group"
      aria-label="Content to record"
      css={contentCaptureCheckboxesCSS}
    >
      <Checkbox
        isSelected={contentCapture.shouldLogPrompts}
        onChange={(isSelected) =>
          onContentCaptureChange({
            ...contentCapture,
            shouldLogPrompts: isSelected,
          })
        }
      >
        Prompts
      </Checkbox>
      <Checkbox
        isSelected={contentCapture.shouldLogToolDetails}
        onChange={(isSelected) =>
          onContentCaptureChange({
            ...contentCapture,
            shouldLogToolDetails: isSelected,
          })
        }
      >
        Tool inputs
      </Checkbox>
      <Checkbox
        isSelected={contentCapture.shouldLogToolContent}
        onChange={(isSelected) =>
          onContentCaptureChange({
            ...contentCapture,
            shouldLogToolContent: isSelected,
          })
        }
      >
        Tool outputs
      </Checkbox>
    </div>
  );
}
