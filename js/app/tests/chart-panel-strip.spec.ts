import { randomUUID } from "crypto";
import { expect, type Page, test } from "@playwright/test";

async function openScrollingTracesStrip(page: Page) {
  const projectName = `test-chart-strip-${randomUUID().slice(0, 8)}`;
  const createResponse = await page.request.post("/v1/projects", {
    data: { name: projectName },
  });
  expect(createResponse.ok()).toBeTruthy();
  const { data: project } = await createResponse.json();

  // A project shows its tabs, and so its charts, once it has a trace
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
            attributes: {},
          },
        ],
      },
    }
  );
  expect(spanResponse.ok()).toBeTruthy();

  // Too narrow for the traces tab's three default charts side by side
  await page.setViewportSize({ width: 900, height: 800 });
  await page.goto(`/projects/${project.id}/traces`);

  const scroller = page.getByRole("region", { name: "3 charts" });
  await expect(scroller).toBeVisible();
  return scroller;
}

test.describe("Chart panel strip", () => {
  test("a position mark scrolls its chart into view and leaves the strip focused", async ({
    page,
  }) => {
    const scroller = await openScrollingTracesStrip(page);
    const marks = page.locator(".chart-panel-strip__position-mark");
    await expect(marks).toHaveCount(3);
    await expect(marks.last()).toHaveAttribute("data-in-view", "false");

    await marks.last().click();

    await expect(marks.last()).toHaveAttribute("data-in-view", "true");
    await expect(marks.first()).toHaveAttribute("data-in-view", "false");
    await expect(scroller).toBeFocused();
  });

  test("the scrolled content insets the first chart by the page gutter", async ({
    page,
  }) => {
    const scroller = await openScrollingTracesStrip(page);
    const firstPanel = scroller.locator(".chart-panel-strip__grid > *").first();
    const scrollerBox = await scroller.boundingBox();
    const firstPanelBox = await firstPanel.boundingBox();
    expect(firstPanelBox!.x).toBeGreaterThan(scrollerBox!.x);
  });

  // Chromium and Firefox make any scroller focusable; WebKit, as in Safari,
  // focuses it only for the strip's own tabindex
  test("the scrolling strip takes keyboard focus", async ({ page }) => {
    const scroller = await openScrollingTracesStrip(page);
    await scroller.focus();
    await expect(scroller).toBeFocused();
  });

  test("arrow keys scroll the focused strip", async ({ page, browserName }) => {
    test.skip(
      browserName === "webkit",
      "Playwright's WebKit does not scroll a focused scroller on arrow keys, even on a bare page"
    );
    const scroller = await openScrollingTracesStrip(page);
    await scroller.focus();
    await page.keyboard.press("ArrowRight");
    await expect
      .poll(() => scroller.evaluate((element) => element.scrollLeft))
      .toBeGreaterThan(0);
  });
});
