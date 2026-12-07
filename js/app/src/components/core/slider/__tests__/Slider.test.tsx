import { act } from "react";
import type { Root } from "react-dom/client";
import { createRoot } from "react-dom/client";
import { userEvent } from "storybook/test";

import type { SliderProps } from "@phoenix/components/core/slider";
import { Slider, SliderNumberField } from "@phoenix/components/core/slider";

function TemperatureSlider(props: Partial<SliderProps<number>>) {
  return <Slider label="Temperature" minValue={0} maxValue={10} {...props} />;
}

describe("Slider", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  const getThumbInput = () => {
    const input = container.querySelector<HTMLInputElement>(
      'input[type="range"]'
    );
    expect(input).not.toBeNull();
    return input!;
  };

  it("stays focusable but doesn't change value when read-only", async () => {
    const onChange = vi.fn();
    const onChangeEnd = vi.fn();
    act(() => {
      root.render(
        <TemperatureSlider
          isReadOnly
          defaultValue={4}
          onChange={onChange}
          onChangeEnd={onChangeEnd}
        />
      );
    });
    const user = userEvent.setup();

    await act(async () => user.tab());
    expect(document.activeElement).toBe(getThumbInput());

    await act(async () => user.keyboard("{ArrowRight}{End}"));

    expect(getThumbInput().value).toBe("4");
    expect(onChange).not.toHaveBeenCalled();
    expect(onChangeEnd).not.toHaveBeenCalled();
  });

  it("shows a controlled value when read-only", () => {
    act(() => {
      root.render(<TemperatureSlider isReadOnly value={7} />);
    });

    expect(getThumbInput().value).toBe("7");
  });

  it("holds the value chosen while editable once it becomes read-only", async () => {
    act(() => {
      root.render(<TemperatureSlider defaultValue={4} />);
    });
    const user = userEvent.setup();

    act(() => getThumbInput().focus());
    await act(async () => user.keyboard("{ArrowRight}"));
    expect(getThumbInput().value).toBe("5");

    act(() => {
      root.render(<TemperatureSlider defaultValue={4} isReadOnly />);
    });

    expect(getThumbInput().value).toBe("5");
  });

  it("makes its number field read-only", () => {
    act(() => {
      root.render(
        <TemperatureSlider isReadOnly defaultValue={4}>
          <SliderNumberField />
        </TemperatureSlider>
      );
    });

    const numberInput = container.querySelector<HTMLInputElement>(
      'input:not([type="range"])'
    );
    expect(numberInput?.readOnly).toBe(true);
  });
});
