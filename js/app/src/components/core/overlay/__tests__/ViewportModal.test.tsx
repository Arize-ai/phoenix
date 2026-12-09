import { act, useState, type ReactNode } from "react";
import { Button, Dialog, DialogTrigger, Heading } from "react-aria-components";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { OverlayFrameProvider, useOverlayFrame } from "../frame";
import { Modal, ModalOverlay } from "../Modal";
import { ViewportModal, ViewportModalOverlay } from "../ViewportModal";

function Frame({ children }: { children: ReactNode }) {
  return (
    <OverlayFrameProvider>
      <FrameContent>{children}</FrameContent>
    </OverlayFrameProvider>
  );
}

function FrameContent({ children }: { children: ReactNode }) {
  const frame = useOverlayFrame();
  return (
    <div ref={frame?.setApplicationViewportElement}>
      <main
        data-testid="viewport-content"
        inert={frame?.isViewportBlocked || undefined}
      >
        {children}
      </main>
      <div
        data-testid="drawer-plane"
        inert={frame?.isViewportBlocked || undefined}
        ref={frame?.setDrawerHostElement}
      />
      <div
        data-testid="viewport-modal-plane"
        ref={frame?.setViewportModalHostElement}
      />
      <aside
        data-testid="assistant-rail"
        data-viewport-modal-interaction-exempt=""
      >
        <button type="button">Rail action</button>
      </aside>
    </div>
  );
}

function TriggeredViewportModal({
  isDismissable = false,
}: {
  isDismissable?: boolean;
} = {}) {
  return (
    <DialogTrigger>
      <Button>Open form</Button>
      <ViewportModalOverlay isDismissable={isDismissable}>
        <ViewportModal>
          <Dialog>
            <Heading slot="title">Edit dataset</Heading>
            <Button>Change section</Button>
            <DialogTrigger>
              <Button>Delete dataset</Button>
              <ModalOverlay>
                <Modal>
                  <Dialog>
                    <Heading slot="title">Confirm deletion</Heading>
                    <Button slot="close">Cancel deletion</Button>
                  </Dialog>
                </Modal>
              </ModalOverlay>
            </DialogTrigger>
            <Button slot="close">Close form</Button>
          </Dialog>
        </ViewportModal>
      </ViewportModalOverlay>
    </DialogTrigger>
  );
}

function ConfirmingViewportModal() {
  const [isOpen, setIsOpen] = useState(true);
  const [isConfirmOpen, setIsConfirmOpen] = useState(false);
  return (
    <ViewportModalOverlay
      isOpen={isOpen}
      onOpenChange={setIsOpen}
      shouldClose={() => {
        setIsConfirmOpen(true);
        return false;
      }}
    >
      <ViewportModal>
        <Dialog aria-label="Form">
          <Button slot="close">Close form</Button>
          {isConfirmOpen ? <p>Discard changes?</p> : null}
        </Dialog>
      </ViewportModal>
    </ViewportModalOverlay>
  );
}

function LateClosingViewportModal() {
  const [isClosing, setIsClosing] = useState(false);
  return (
    <ViewportModalOverlay isOpen onOpenChange={() => setIsClosing(true)}>
      <ViewportModal>
        <Dialog aria-label="Form">
          <Button slot="close">Close form</Button>
          {isClosing ? <p>Closing</p> : null}
        </Dialog>
      </ViewportModal>
    </ViewportModalOverlay>
  );
}

function ControlledViewportModals() {
  const [isFirstOpen, setIsFirstOpen] = useState(true);
  const [isSecondOpen, setIsSecondOpen] = useState(true);
  return (
    <>
      <button type="button" onClick={() => setIsFirstOpen(false)}>
        Close first
      </button>
      <button type="button" onClick={() => setIsSecondOpen(false)}>
        Close second
      </button>
      <ViewportModalOverlay isOpen={isFirstOpen} onOpenChange={setIsFirstOpen}>
        <ViewportModal>
          <Dialog aria-label="First form" />
        </ViewportModal>
      </ViewportModalOverlay>
      <ViewportModalOverlay
        isOpen={isSecondOpen}
        onOpenChange={setIsSecondOpen}
      >
        <ViewportModal>
          <Dialog aria-label="Second form" />
        </ViewportModal>
      </ViewportModalOverlay>
    </>
  );
}

describe("ViewportModal", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
    vi.restoreAllMocks();
  });

  it("keeps the viewport blocked until the last viewport modal closes", () => {
    act(() =>
      root.render(
        <Frame>
          <ControlledViewportModals />
        </Frame>
      )
    );

    const content = container.querySelector('[data-testid="viewport-content"]');
    const buttons = Array.from(
      container.querySelectorAll<HTMLButtonElement>("main > button")
    );
    expect(content?.hasAttribute("inert")).toBe(true);

    act(() => buttons[0]?.click());
    expect(content?.hasAttribute("inert")).toBe(true);

    act(() => buttons[1]?.click());
    expect(content?.hasAttribute("inert")).toBe(false);
  });

  it("keeps the viewport blocked when its owner refuses a close", () => {
    act(() =>
      root.render(
        <Frame>
          <ConfirmingViewportModal />
        </Frame>
      )
    );
    const closeButton = Array.from(
      container.querySelectorAll<HTMLButtonElement>('[role="dialog"] button')
    ).find((button) => button.textContent === "Close form");
    act(() => closeButton?.click());

    expect(container.querySelector('[role="dialog"] p')?.textContent).toBe(
      "Discard changes?"
    );
    expect(
      container
        .querySelector('[data-testid="viewport-content"]')
        ?.hasAttribute("inert")
    ).toBe(true);
  });

  it("releases the viewport on close even when the overlay renders again before it unmounts", () => {
    act(() =>
      root.render(
        <Frame>
          <LateClosingViewportModal />
        </Frame>
      )
    );
    const closeButton = Array.from(
      container.querySelectorAll<HTMLButtonElement>('[role="dialog"] button')
    ).find((button) => button.textContent === "Close form");
    act(() => closeButton?.click());

    expect(container.querySelector('[role="dialog"] p')?.textContent).toBe(
      "Closing"
    );
    expect(
      container
        .querySelector('[data-testid="viewport-content"]')
        ?.hasAttribute("inert")
    ).toBe(false);
  });

  it("does not dismiss when the collaborative rail is pressed", () => {
    act(() =>
      root.render(
        <Frame>
          <TriggeredViewportModal isDismissable />
        </Frame>
      )
    );
    act(() =>
      container.querySelector<HTMLButtonElement>("main button")?.click()
    );

    const railButton = container.querySelector<HTMLButtonElement>(
      '[data-testid="assistant-rail"] button'
    );
    act(() => railButton?.click());

    expect(container.querySelector('[role="dialog"]')).not.toBeNull();
  });

  it("clears the trigger press responder inside the portaled dialog", () => {
    act(() =>
      root.render(
        <Frame>
          <TriggeredViewportModal />
        </Frame>
      )
    );
    act(() =>
      container.querySelector<HTMLButtonElement>("main button")?.click()
    );

    const sectionButton = Array.from(
      container.querySelectorAll<HTMLButtonElement>('[role="dialog"] button')
    ).find((button) => button.textContent === "Change section");
    act(() => sectionButton?.click());

    expect(container.querySelector('[role="dialog"]')).not.toBeNull();
  });

  it("lets a nested window modal block the form and rail, then restores Tier 1", async () => {
    act(() =>
      root.render(
        <Frame>
          <TriggeredViewportModal />
        </Frame>
      )
    );
    act(() =>
      container.querySelector<HTMLButtonElement>("main button")?.click()
    );

    const rail = container.querySelector('[data-testid="assistant-rail"]');
    const viewportContent = container.querySelector(
      '[data-testid="viewport-content"]'
    );
    const tier1Dialog = container.querySelector('[role="dialog"]');
    const deleteButton = Array.from(
      container.querySelectorAll<HTMLButtonElement>('[role="dialog"] button')
    ).find((button) => button.textContent === "Delete dataset");

    expect(rail?.closest("[inert]")).toBeNull();
    act(() => deleteButton?.click());

    const tier2Overlay = document.body.querySelector(
      '[data-testid="modal-overlay"]'
    );
    expect(tier2Overlay).not.toBeNull();
    // jsdom lacks native inert, so React Aria uses its aria-hidden fallback.
    expect(rail?.closest('[inert], [aria-hidden="true"]')).not.toBeNull();
    expect(
      tier1Dialog?.closest('[inert], [aria-hidden="true"]')
    ).not.toBeNull();

    const cancelButton = Array.from(
      document.body.querySelectorAll<HTMLButtonElement>(
        '[data-testid="modal-overlay"] button'
      )
    ).find((button) => button.textContent === "Cancel deletion");
    act(() => cancelButton?.click());
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 20));
    });

    expect(
      document.body.querySelector('[data-testid="modal-overlay"]')
    ).toBeNull();
    expect(container.querySelector('[role="dialog"]')).not.toBeNull();
    expect(viewportContent?.hasAttribute("inert")).toBe(true);
    expect(rail?.closest("[inert]")).toBeNull();
  });
});
