import { act } from "react";
import { Label } from "react-aria-components";
import type { Root } from "react-dom/client";
import { createRoot } from "react-dom/client";
import { userEvent } from "storybook/test";

import { Button } from "@phoenix/components/core/button";
import { ListBox } from "@phoenix/components/core/listbox";
import { Popover } from "@phoenix/components/core/overlay";
import type { SelectProps } from "@phoenix/components/core/select";
import {
  Select,
  SelectItem,
  SelectValue,
} from "@phoenix/components/core/select";

function RoleSelect(props: Partial<SelectProps>) {
  return (
    <Select {...props}>
      <Label>Role</Label>
      <Button>
        <SelectValue />
      </Button>
      <Popover>
        <ListBox>
          <SelectItem id="ADMIN">Admin</SelectItem>
          <SelectItem id="MEMBER">Member</SelectItem>
          <SelectItem id="VIEWER">Viewer</SelectItem>
        </ListBox>
      </Popover>
    </Select>
  );
}

describe("Select", () => {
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

  const getTrigger = () => {
    const trigger = container.querySelector<HTMLButtonElement>("button");
    expect(trigger).not.toBeNull();
    return trigger!;
  };

  it("stays focusable but neither opens nor changes value when read-only", async () => {
    const onChange = vi.fn();
    const onSelectionChange = vi.fn();
    act(() => {
      root.render(
        <RoleSelect
          isReadOnly
          defaultSelectedKey="MEMBER"
          onChange={onChange}
          onSelectionChange={onSelectionChange}
        />
      );
    });
    const user = userEvent.setup();

    await act(async () => user.tab());
    expect(document.activeElement).toBe(getTrigger());

    await act(async () => user.keyboard("{ArrowRight}v{Enter}"));
    await act(async () => user.click(getTrigger()));

    expect(document.querySelector('[role="listbox"]')).toBeNull();
    expect(getTrigger().textContent).toBe("Member");
    expect(onChange).not.toHaveBeenCalled();
    expect(onSelectionChange).not.toHaveBeenCalled();
  });

  it("shows a controlled value when read-only", () => {
    act(() => {
      root.render(<RoleSelect isReadOnly value="VIEWER" />);
    });

    expect(getTrigger().textContent).toBe("Viewer");
  });

  it("holds the value chosen while editable once it becomes read-only", async () => {
    act(() => {
      root.render(<RoleSelect defaultSelectedKey="ADMIN" />);
    });
    const user = userEvent.setup();

    act(() => getTrigger().focus());
    await act(async () => user.keyboard("{ArrowRight}"));
    expect(getTrigger().textContent).toBe("Member");

    act(() => {
      root.render(<RoleSelect defaultSelectedKey="ADMIN" isReadOnly />);
    });
    act(() => getTrigger().focus());
    await act(async () => user.keyboard("{ArrowRight}"));

    expect(getTrigger().textContent).toBe("Member");
  });
});
