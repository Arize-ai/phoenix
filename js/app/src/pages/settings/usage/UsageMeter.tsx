import { css } from "@emotion/react";
import { Meter } from "react-aria-components";

/**
 * The height of the meter's track.
 */
const USAGE_METER_HEIGHT = "var(--global-dimension-size-75)";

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
  isHigh = false,
}: {
  value: number;
  maxValue: number;
  /** The accessible name of the meter. */
  label: string;
  /** Whether the meter shows usage as high. */
  isHigh?: boolean;
}) {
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
