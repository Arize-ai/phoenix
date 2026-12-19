import { css } from "@emotion/react";
import { Meter } from "react-aria-components";

/**
 * The height of the meter's track.
 */
export const USAGE_METER_HEIGHT = "var(--global-dimension-size-75)";

const usageMeterCSS = css`
  width: 100%;
  .usage-meter__track {
    height: ${USAGE_METER_HEIGHT};
    border-radius: var(--global-rounding-small);
    background-color: var(--global-color-gray-200);
    overflow: hidden;
  }
  .usage-meter__fill {
    height: 100%;
    border-radius: var(--global-rounding-small);
    background-color: var(--global-color-gray-700);
  }
  &[data-is-high="true"] .usage-meter__fill {
    background-color: var(--global-color-danger);
  }
`;

/**
 * A horizontal meter of how much of a limit is used, e.g. database storage
 * out of its capacity.
 */
export function UsageMeter({
  value,
  maxValue,
  label,
  highUsageRatio,
}: {
  value: number;
  maxValue: number;
  /** The accessible name of the meter. */
  label: string;
  /**
   * The share of `maxValue`, from 0 to 1, at and above which the meter shows
   * usage as high. Without it, usage never shows as high.
   */
  highUsageRatio?: number;
}) {
  const isHigh =
    highUsageRatio != null &&
    maxValue > 0 &&
    value / maxValue >= highUsageRatio;
  return (
    <Meter
      aria-label={label}
      value={Math.min(value, maxValue)}
      maxValue={maxValue}
      className="usage-meter"
      css={usageMeterCSS}
      data-is-high={isHigh}
    >
      {({ percentage }) => (
        <div className="usage-meter__track">
          <div
            className="usage-meter__fill"
            style={{ width: `${percentage}%` }}
          />
        </div>
      )}
    </Meter>
  );
}
