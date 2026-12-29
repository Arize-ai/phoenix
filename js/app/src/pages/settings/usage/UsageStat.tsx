import { css } from "@emotion/react";
import type { ReactNode } from "react";

import { Text } from "@phoenix/components";

const usageStatCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-50);
  min-width: 0;

  .usage-stat__label {
    display: flex;
    align-items: center;
    gap: var(--global-dimension-size-75);
  }

  .usage-stat__value {
    display: flex;
    align-items: baseline;
    gap: var(--global-dimension-size-100);
    flex-wrap: wrap;
  }

  .usage-stat__detail {
    display: flex;
    flex-direction: column;
    gap: var(--global-dimension-size-100);
    margin-top: auto;
    padding-top: var(--global-dimension-size-100);
  }
`;

/**
 * One usage figure: a label, the value in large type, and any detail under
 * it, such as a meter or a comparison.
 */
export function UsageStat({
  label,
  labelIcon,
  value,
  valueDetail,
  children,
}: {
  label: string;
  /** An icon shown before the label. */
  labelIcon?: ReactNode;
  value: ReactNode;
  /** Text after the value, such as the total the value is part of. */
  valueDetail?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <div className="usage-stat" css={usageStatCSS}>
      <Text size="S" color="text-700" className="usage-stat__label">
        {labelIcon}
        {label}
      </Text>
      <span className="usage-stat__value">
        <Text size="XL" fontFamily="mono">
          {value}
        </Text>
        {valueDetail && (
          <Text size="S" color="text-700">
            {valueDetail}
          </Text>
        )}
      </span>
      {children && <div className="usage-stat__detail">{children}</div>}
    </div>
  );
}
