import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import type { AgentUIMessage } from "@phoenix/agent/chat/types";
import { ThemeProvider } from "@phoenix/contexts";
import { AgentContext } from "@phoenix/contexts/AgentContext";
import { createAgentStore } from "@phoenix/store/agentStore";

import { AssistantMessageActions } from "../AssistantMessageActions";

const copyToClipboard = vi.hoisted(() => vi.fn());
vi.mock("copy-to-clipboard", () => ({ default: copyToClipboard }));

installTestMatchMedia();
installTestStorage();

const MESSAGE: AgentUIMessage = {
  id: "message-1",
  role: "assistant",
  parts: [{ type: "text", text: "Here is your answer." }],
  metadata: {
    phoenix: {
      type: "assistant",
      sessionId: "session-1",
      turnTraceContext: {
        traceId: "trace-1",
        rootSpanId: "span-1",
        startedAt: "2026-01-01T00:00:00.000Z",
      },
    },
  },
};

type RecordedRequest = { method: string; url: string; body: unknown };

let container: HTMLDivElement;
let root: Root;
let requests: RecordedRequest[];
let explanationErrorDetail: unknown;
let explanationResponseGate: Promise<void> | null;
let explanationErrorStatus: number;
let explanationErrorText: { body: string; contentType: string } | null;

beforeEach(() => {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
  requests = [];
  explanationErrorDetail = null;
  explanationResponseGate = null;
  explanationErrorStatus = 422;
  explanationErrorText = null;
  copyToClipboard.mockReset();
  vi.stubGlobal("fetch", async (input: Request | string) => {
    if (typeof input === "string") {
      // The token refresh after a 401; failing it starts the login redirect
      return new Response(null, { status: 401 });
    }
    const text = await input.text();
    const body = text ? JSON.parse(text) : null;
    requests.push({ method: input.method, url: input.url, body });
    const hasExplanation = body?.data?.[0]?.result?.explanation != null;
    if (hasExplanation && explanationResponseGate) {
      await explanationResponseGate;
    }
    if (hasExplanation && explanationErrorText != null) {
      return new Response(explanationErrorText.body, {
        status: explanationErrorStatus,
        headers: { "Content-Type": explanationErrorText.contentType },
      });
    }
    if (hasExplanation && explanationErrorDetail != null) {
      return new Response(JSON.stringify({ detail: explanationErrorDetail }), {
        status: explanationErrorStatus,
        headers: { "Content-Type": "application/json" },
      });
    }
    return new Response(JSON.stringify({ data: [{ id: "annotation-1" }] }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  });
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
});

async function renderActions() {
  const store = createAgentStore({});
  await act(async () => {
    root.render(
      <ThemeProvider themeMode="light" disableBodyTheme>
        <AgentContext.Provider value={store}>
          <AssistantMessageActions message={MESSAGE} />
        </AgentContext.Provider>
      </ThemeProvider>
    );
  });
}

function getButtonByLabel(label: string) {
  const button = document.querySelector<HTMLButtonElement>(
    `button[aria-label="${label}"]`
  );
  if (!button) {
    throw new Error(`Expected a "${label}" button`);
  }
  return button;
}

function getButtonByText(text: string) {
  const button = Array.from(document.querySelectorAll("button")).find(
    (candidate) => candidate.textContent === text
  );
  if (!button) {
    throw new Error(`Expected a "${text}" button`);
  }
  return button;
}

function findExplanationField() {
  return document.querySelector<HTMLTextAreaElement>("textarea");
}

async function pressButton(button: HTMLButtonElement) {
  await act(async () => {
    button.click();
  });
}

/**
 * Sends the pointer sequence a browser fires for a click, which the
 * popover's outside-press handling listens for and `click()` alone skips
 */
async function pressWithPointer(element: HTMLElement) {
  await act(async () => {
    element.dispatchEvent(
      new PointerEvent("pointerdown", { bubbles: true, button: 0 })
    );
    element.dispatchEvent(
      new MouseEvent("mousedown", { bubbles: true, button: 0 })
    );
    element.focus();
    element.dispatchEvent(
      new PointerEvent("pointerup", { bubbles: true, button: 0 })
    );
    element.dispatchEvent(
      new MouseEvent("mouseup", { bubbles: true, button: 0 })
    );
    element.click();
  });
}

async function typeExplanation(text: string) {
  const textarea = findExplanationField();
  if (!textarea) {
    throw new Error("Expected the explanation field to render");
  }
  const setValue = Object.getOwnPropertyDescriptor(
    HTMLTextAreaElement.prototype,
    "value"
  )?.set;
  await act(async () => {
    setValue?.call(textarea, text);
    textarea.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

function getAnnotationPosts() {
  return requests.filter((request) => request.method === "POST");
}

function getRequestsByMethod(method: string) {
  return requests.filter((request) => request.method === method);
}

function getPostedLabels() {
  return getAnnotationPosts().map(
    (request) =>
      (request.body as { data: { result: { label: string } }[] }).data[0].result
        .label
  );
}

describe("AssistantMessageActions", () => {
  it("asks for an optional explanation after a thumbs up is saved", async () => {
    await renderActions();

    await pressButton(getButtonByLabel("Thumbs up"));

    expect(getAnnotationPosts()).toHaveLength(2);
    expect(findExplanationField()).not.toBeNull();
  });

  it("does not ask for an explanation after a thumbs down", async () => {
    await renderActions();

    await pressButton(getButtonByLabel("Thumbs down"));

    expect(getAnnotationPosts()).toHaveLength(2);
    expect(findExplanationField()).toBeNull();
  });

  it("updates the same span and trace annotations with the explanation", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));
    const [spanPost, tracePost] = getAnnotationPosts();

    await typeExplanation("  Clear and correct.  ");
    await pressButton(getButtonByText("Send"));

    const explanationPosts = getAnnotationPosts().slice(2);
    expect(explanationPosts).toHaveLength(2);
    const urls = explanationPosts.map((request) => new URL(request.url));
    expect(urls.map((url) => url.pathname).sort()).toEqual(
      [new URL(spanPost.url).pathname, new URL(tracePost.url).pathname].sort()
    );
    for (const request of explanationPosts) {
      const [annotation] = (
        request.body as {
          data: {
            identifier: string;
            result: { label: string; score: number; explanation: string };
          }[];
        }
      ).data;
      expect(annotation.identifier).toBe("anon:message-1");
      expect(annotation.result).toEqual({
        label: "positive",
        score: 1,
        explanation: "Clear and correct.",
      });
    }
    expect(findExplanationField()).toBeNull();
  });

  it("keeps the thumbs up without sending anything when skipped", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));

    await pressButton(getButtonByText("Skip"));

    expect(getAnnotationPosts()).toHaveLength(2);
    expect(findExplanationField()).toBeNull();
  });

  it("shows the error and keeps the explanation when saving it fails", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));
    explanationErrorDetail = "Annotation rejected";

    await typeExplanation("Clear and correct.");
    await pressButton(getButtonByText("Send"));

    expect(document.body.textContent).toContain("Annotation rejected");
    expect(findExplanationField()?.value).toBe("Clear and correct.");
  });

  it("shows validation messages when the server returns a list of errors", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));
    explanationErrorDetail = [
      { loc: ["body"], msg: "Explanation is too long", type: "value_error" },
    ];

    await typeExplanation("Clear and correct.");
    await pressButton(getButtonByText("Send"));

    expect(document.body.textContent).toContain("Explanation is too long");
  });

  it("shows a short plain-text error body as the save error", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));
    explanationErrorStatus = 503;
    explanationErrorText = {
      body: "Service temporarily unavailable",
      contentType: "text/plain",
    };

    await typeExplanation("Clear and correct.");
    await pressButton(getButtonByText("Send"));

    expect(document.body.textContent).toContain(
      "Service temporarily unavailable"
    );
  });

  it("shows the status instead of an HTML error page", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));
    explanationErrorStatus = 502;
    explanationErrorText = {
      body: `<html><body><h1>502 Bad Gateway</h1>${"<p>proxy</p>".repeat(200)}</body></html>`,
      contentType: "text/html",
    };

    await typeExplanation("Clear and correct.");
    await pressButton(getButtonByText("Send"));

    expect(document.body.textContent).toContain(
      "Request failed with status 502"
    );
    expect(document.body.textContent).not.toContain("proxy");
    expect(findExplanationField()?.value).toBe("Clear and correct.");
  });

  it("leaves the rating buttons reachable while the prompt is open", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));

    expect(findExplanationField()).not.toBeNull();
    expect(
      getButtonByLabel("Thumbs down").closest('[aria-hidden="true"]')
    ).toBeNull();
  });

  it("closes the prompt on a press outside it", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));

    await act(async () => {
      document.body.dispatchEvent(
        new PointerEvent("pointerdown", { bubbles: true, button: 0 })
      );
      document.body.click();
    });

    expect(findExplanationField()).toBeNull();
    expect(getAnnotationPosts()).toHaveLength(2);
  });

  it("marks thumbs up as expanded while the prompt is open", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));

    expect(getButtonByLabel("Thumbs up").getAttribute("aria-expanded")).toBe(
      "true"
    );

    await pressButton(getButtonByText("Skip"));

    expect(
      getButtonByLabel("Thumbs up").getAttribute("aria-expanded")
    ).toBeNull();
  });

  it("opens the trace in one press while the prompt is open", async () => {
    const openWindow = vi.spyOn(window, "open").mockImplementation(() => null);
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));
    expect(findExplanationField()).not.toBeNull();

    await pressWithPointer(getButtonByLabel("Trace"));

    expect(findExplanationField()).toBeNull();
    expect(openWindow).toHaveBeenCalledTimes(1);
  });

  it("copies the response in one press while the prompt is open", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));
    expect(findExplanationField()).not.toBeNull();

    await pressWithPointer(getButtonByLabel("Copy"));

    expect(findExplanationField()).toBeNull();
    expect(copyToClipboard).toHaveBeenCalledWith("Here is your answer.");
  });

  it("leaves focus in the chat input when it is pressed while the prompt is open", async () => {
    const chatInput = document.createElement("textarea");
    chatInput.setAttribute("aria-label", "Chat input");
    document.body.appendChild(chatInput);
    try {
      await renderActions();
      await pressButton(getButtonByLabel("Thumbs up"));
      expect(findExplanationField()).not.toBeNull();

      await pressWithPointer(chatInput);

      expect(document.querySelector("textarea:not([aria-label])")).toBeNull();
      expect(document.activeElement).toBe(chatInput);
    } finally {
      chatInput.remove();
    }
  });

  it("returns focus to thumbs up when the prompt is skipped", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));

    await pressButton(getButtonByText("Skip"));

    expect(document.activeElement).toBe(getButtonByLabel("Thumbs up"));
  });

  it("returns focus to thumbs up when the prompt is closed with Escape", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));

    await act(async () => {
      findExplanationField()?.dispatchEvent(
        new KeyboardEvent("keydown", { key: "Escape", bubbles: true })
      );
    });

    expect(findExplanationField()).toBeNull();
    expect(document.activeElement).toBe(getButtonByLabel("Thumbs up"));
  });

  it("moves focus back to the explanation after a failed save", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));
    explanationErrorDetail = "Annotation rejected";

    await typeExplanation("Clear and correct.");
    await pressButton(getButtonByText("Send"));

    expect(document.activeElement).toBe(findExplanationField());
  });

  it("switches to thumbs down from the open prompt", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));
    expect(findExplanationField()).not.toBeNull();

    await pressWithPointer(getButtonByLabel("Thumbs down"));

    expect(getPostedLabels()).toEqual([
      "positive",
      "positive",
      "negative",
      "negative",
    ]);
    expect(findExplanationField()).toBeNull();
  });

  it("undoes the thumbs up from the open prompt", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));
    expect(findExplanationField()).not.toBeNull();

    await pressWithPointer(getButtonByLabel("Thumbs up"));

    expect(getRequestsByMethod("DELETE")).toHaveLength(2);
    expect(findExplanationField()).toBeNull();
  });

  it("does not show the login redirect as a save error", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));
    explanationErrorDetail = "Not authenticated";
    explanationErrorStatus = 401;

    await typeExplanation("Clear and correct.");
    await pressButton(getButtonByText("Send"));

    expect(document.body.textContent).not.toContain("Redirecting to log in");
    expect(document.querySelector('[role="alert"]')).toBeNull();
  });

  it("keeps the prompt open and the ratings locked while the explanation saves", async () => {
    await renderActions();
    await pressButton(getButtonByLabel("Thumbs up"));
    let releaseExplanation = () => {};
    explanationResponseGate = new Promise((resolve) => {
      releaseExplanation = resolve;
    });

    await typeExplanation("Clear and correct.");
    await pressButton(getButtonByText("Send"));
    await act(async () => {
      findExplanationField()?.dispatchEvent(
        new KeyboardEvent("keydown", { key: "Escape", bubbles: true })
      );
    });

    expect(findExplanationField()).not.toBeNull();
    expect(getButtonByLabel("Thumbs down").disabled).toBe(true);

    await pressButton(getButtonByLabel("Thumbs down"));
    await act(async () => {
      releaseExplanation();
    });

    expect(getPostedLabels()).toEqual([
      "positive",
      "positive",
      "positive",
      "positive",
    ]);
    expect(findExplanationField()).toBeNull();
    expect(getButtonByLabel("Thumbs down").disabled).toBe(false);
  });
});
