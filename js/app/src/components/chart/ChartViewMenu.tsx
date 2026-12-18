import { css } from "@emotion/react";
import { type ReactNode, useId } from "react";

import { DialogTrigger, Label } from "@phoenix/components";
import {
  Button,
  Flex,
  Icon,
  Icons,
  Popover,
  SegmentedControl,
  SegmentedControlItem,
  View,
} from "@phoenix/components/core";
import { fieldBaseCSS } from "@phoenix/components/core/field/styles";

const fieldCSS = css(
  fieldBaseCSS,
  css`
    display: flex;
    flex-direction: column;
  `
);

/**
 * A chart panel's ⋯ menu of view options, each a `ChartViewMenuField`.
 */
export function ChartViewMenu({
  "aria-label": ariaLabel,
  children,
}: {
  "aria-label": string;
  children: ReactNode;
}) {
  return (
    <DialogTrigger>
      <Button
        size="S"
        aria-label={ariaLabel}
        leadingVisual={<Icon svg={<Icons.MoreHorizontal />} />}
      />
      <Popover placement="bottom end">
        <View padding="size-100">
          <Flex direction="column" gap="size-100">
            {children}
          </Flex>
        </View>
      </Popover>
    </DialogTrigger>
  );
}

/** One labeled choice in a `ChartViewMenu`. */
export function ChartViewMenuField<TKey extends string>({
  label,
  options,
  selectedKey,
  onSelectionChange,
}: {
  label: string;
  options: ReadonlyArray<{ id: TKey; label: string }>;
  selectedKey: TKey;
  onSelectionChange: (key: TKey) => void;
}) {
  const labelId = useId();
  return (
    <div css={fieldCSS}>
      <Label id={labelId}>{label}</Label>
      <SegmentedControl
        aria-labelledby={labelId}
        size="S"
        selectedKey={selectedKey}
        onSelectionChange={(key) => {
          const option = options.find(({ id }) => id === key);
          if (option != null) {
            onSelectionChange(option.id);
          }
        }}
      >
        {options.map(({ id, label: optionLabel }) => (
          <SegmentedControlItem key={id} id={id}>
            {optionLabel}
          </SegmentedControlItem>
        ))}
      </SegmentedControl>
    </div>
  );
}
