import { randomUUID } from "crypto";
import { expect, test, type Locator, type Page } from "@playwright/test";

async function createProjectWithSpan({
  page,
  projectName,
}: {
  page: Page;
  projectName: string;
}): Promise<string> {
  const createResponse = await page.request.post("/v1/projects", {
    data: { name: projectName },
  });
  expect(createResponse.ok()).toBeTruthy();
  const projectId: string = (await createResponse.json()).data.id;
  const now = new Date();
  const spanResponse = await page.request.post(
    `/v1/projects/${encodeURIComponent(projectName)}/spans`,
    {
      data: {
        data: [
          {
            name: "seed-span",
            context: {
              trace_id: randomUUID().replace(/-/g, ""),
              span_id: randomUUID().replace(/-/g, "").slice(0, 16),
            },
            span_kind: "CHAIN",
            parent_id: null,
            start_time: new Date(now.getTime() - 50).toISOString(),
            end_time: now.toISOString(),
            status_code: "OK",
            attributes: { "input.value": "hello" },
          },
        ],
      },
    }
  );
  expect(spanResponse.ok()).toBeTruthy();
  return projectId;
}

async function scrollAndMeasureMessage({
  message,
  scrollLeft,
}: {
  message: Locator;
  scrollLeft: number;
}) {
  return message.evaluate((element, left) => {
    let scrollContainer = element.parentElement;
    while (
      scrollContainer &&
      !/^(auto|scroll)$/.test(getComputedStyle(scrollContainer).overflowX)
    ) {
      scrollContainer = scrollContainer.parentElement;
    }
    if (!scrollContainer) {
      throw new Error("No horizontally scrolling ancestor");
    }
    scrollContainer.scrollLeft = Math.min(
      left,
      scrollContainer.scrollWidth - scrollContainer.clientWidth
    );
    const containerRect = scrollContainer.getBoundingClientRect();
    const messageRect = element.getBoundingClientRect();
    return {
      scrollLeft: scrollContainer.scrollLeft,
      containerLeft: containerRect.left,
      containerRight: containerRect.left + scrollContainer.clientWidth,
      messageLeft: messageRect.left,
      messageRight: messageRect.right,
      scrollWidth: scrollContainer.scrollWidth,
      clientWidth: scrollContainer.clientWidth,
    };
  }, scrollLeft);
}

function expectCenteredInVisibleArea(
  measurement: Awaited<ReturnType<typeof scrollAndMeasureMessage>>
) {
  expect(measurement.messageLeft).toBeGreaterThanOrEqual(
    measurement.containerLeft - 1
  );
  expect(measurement.messageRight).toBeLessThanOrEqual(
    measurement.containerRight + 1
  );
  const containerCenter =
    (measurement.containerLeft + measurement.containerRight) / 2;
  const messageCenter =
    (measurement.messageLeft + measurement.messageRight) / 2;
  expect(Math.abs(messageCenter - containerCenter)).toBeLessThanOrEqual(2);
}

test.describe("Table empty state", () => {
  test.use({ viewport: { width: 900, height: 800 } });

  test("stays centered in the visible area while a wide table scrolls", async ({
    page,
  }) => {
    const projectId = await createProjectWithSpan({
      page,
      projectName: `empty-state-${randomUUID()}`,
    });

    await page.goto(
      `/projects/${projectId}/spans?spanFilterCondition=${encodeURIComponent(
        "span_kind == 'NOPE'"
      )}`
    );
    const message = page.getByText(
      "No traces found that match the selected filters"
    );
    await expect(message).toBeVisible();

    const initial = await scrollAndMeasureMessage({ message, scrollLeft: 0 });
    expect(initial.scrollWidth).toBeGreaterThan(initial.clientWidth);
    expectCenteredInVisibleArea(initial);

    const scrolled = await scrollAndMeasureMessage({
      message,
      scrollLeft: Number.MAX_SAFE_INTEGER,
    });
    expect(scrolled.scrollLeft).toBeGreaterThan(0);
    expectCenteredInVisibleArea(scrolled);
  });
});
