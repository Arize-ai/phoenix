import { css } from "@emotion/react";
import type { ReactNode } from "react";

import { Text } from "@phoenix/components";

const usageStatCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-100);
  min-width: 0;
`;

const usageStatValueCSS = css`
  display: flex;
  align-items: baseline;
  gap: var(--global-dimension-size-75);
  flex-wrap: wrap;
`;

/**
 * One usage figure: an optional label, the value in large type, and any
 * detail under it, such as a meter or a comparison.
 */
export function UsageStat({
  label,
  value,
  valueDetail,
  children,
}: {
  label?: string;
  value: ReactNode;
  /** Text after the value on the same line, e.g. "of 50 GB". */
  valueDetail?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <div css={usageStatCSS}>
      {label && (
        <Text size="S" weight="heavy">
          {label}
        </Text>
      )}
      <span css={usageStatValueCSS}>
        <Text size="XL" fontFamily="mono">
          {value}
        </Text>
        {valueDetail && (
          <Text size="S" color="text-700">
            {valueDetail}
          </Text>
        )}
      </span>
      {children}
    </div>
  );
}
