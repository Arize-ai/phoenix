import { css } from "@emotion/react";
import type { Ref } from "react";
import { useState } from "react";
import type { SelectProps as AriaSelectProps } from "react-aria-components";
import { Select as AriaSelect } from "react-aria-components";

import { SizeProvider } from "@phoenix/components/core/contexts/SizeContext";
import { selectCSS } from "@phoenix/components/core/select/styles";
import type {
  SizingProps,
  StylableProps,
} from "@phoenix/components/core/types";

import { fieldBaseCSS } from "../field/styles";

export interface SelectProps<
  T extends object = object,
  M extends "single" | "multiple" = "single",
>
  extends AriaSelectProps<T, M>, SizingProps, StylableProps {
  /**
   * Whether the value can be focused but not changed. react-aria-components
   * leaves this out of Select, so the popover stays closed and the value is
   * held, since the trigger's arrow keys and typing change it while closed.
   */
  isReadOnly?: boolean;
}

function Select<T extends object, M extends "single" | "multiple">({
  ref,
  ...props
}: SelectProps<T, M> & { ref?: Ref<HTMLDivElement> }) {
  const { size = "M", isReadOnly, onChange, ...otherProps } = props;
  // Holding an uncontrolled value needs the latest one, so changes are
  // recorded while the select is editable. The casts are needed because
  // TypeScript can't narrow ValueType<M> from the runtime selectionMode.
  const [uncontrolledValue, setUncontrolledValue] = useState(
    () =>
      (otherProps.defaultValue ??
        otherProps.defaultSelectedKey ??
        (otherProps.selectionMode === "multiple"
          ? []
          : null)) as AriaSelectProps<T, M>["value"]
  );
  const isControlled =
    otherProps.value !== undefined || otherProps.selectedKey !== undefined;
  const valueProps: Partial<AriaSelectProps<T, M>> = isReadOnly
    ? {
        isOpen: false,
        onChange: () => {},
        onSelectionChange: () => {},
        ...(isControlled ? {} : { value: uncontrolledValue }),
      }
    : {
        onChange: (value) => {
          setUncontrolledValue(value as AriaSelectProps<T, M>["value"]);
          onChange?.(value);
        },
      };
  return (
    <SizeProvider size={size}>
      <AriaSelect
        data-size={size}
        data-readonly={isReadOnly || undefined}
        className="select"
        ref={ref}
        css={css(fieldBaseCSS, selectCSS)}
        {...otherProps}
        {...valueProps}
      />
    </SizeProvider>
  );
}

export { Select };
