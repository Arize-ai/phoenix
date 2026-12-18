import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ThemeContext } from "@phoenix/contexts/ThemeContext";

import { DecisionVersionSelector } from "../DecisionVersionSelector";

describe("DecisionVersionSelector", () => {
  let container: HTMLDivElement;
  let root: Root;
  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });
  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });

  it("names the loaded version by its number, not its ID", async () => {
    const environment = createMockEnvironment();
    environment.mock.queueOperationResolver((operation) =>
      MockPayloadGenerator.generate(operation, {
        Node: () => ({ __typename: "DecisionVersion" }),
        String: (context) =>
          context?.name === "sequenceNumber" ? 7 : undefined,
      })
    );
    await act(async () => {
      root.render(
        <RelayEnvironmentProvider environment={environment}>
          <ThemeContext.Provider
            value={{
              theme: "dark",
              themeMode: "dark",
              systemTheme: "dark",
              setThemeMode: vi.fn(),
            }}
          >
            <DecisionVersionSelector
              decision={{
                id: "decision-1",
                name: "triage",
                versionId: "RGVjaXNpb25WZXJzaW9uOjc=",
                tag: null,
              }}
              onSelectVersion={vi.fn()}
              onSelectTag={vi.fn()}
            />
          </ThemeContext.Provider>
        </RelayEnvironmentProvider>
      );
    });
    const button = container.querySelector(
      'button[aria-label="Decision version"]'
    );
    expect(button?.textContent).toBe("v7");
  });
});
