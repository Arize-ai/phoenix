import { randomUUID } from "crypto";
import {
  type APIRequestContext,
  expect,
  type Page,
  test,
} from "@playwright/test";

const EVALUATOR_COUNT = 24;
const EXAMPLE_COUNT = 10;

type CompareGridFixture = {
  datasetId: string;
  baseExperimentId: string;
  compareExperimentId: string;
};

function formatIndex(value: number): string {
  return String(value).padStart(2, "0");
}

async function createCompareGridFixture({
  request,
}: {
  request: APIRequestContext;
}): Promise<CompareGridFixture> {
  const uniqueSuffix = randomUUID().slice(0, 8);
  const inputs = Array.from({ length: EXAMPLE_COUNT }, (_, exampleIndex) => ({
    question: `Compare grid question ${formatIndex(exampleIndex + 1)}`,
  }));
  const outputs = Array.from({ length: EXAMPLE_COUNT }, (_, exampleIndex) => ({
    answer: `Reference answer ${formatIndex(exampleIndex + 1)}`,
  }));

  const createDatasetResponse = await request.post(
    "/v1/datasets/upload?sync=true",
    {
      data: {
        action: "create",
        name: `compare-grid-scroll-${uniqueSuffix}`,
        inputs,
        outputs,
      },
    }
  );
  expect(createDatasetResponse.ok()).toBeTruthy();
  const datasetId: string = (await createDatasetResponse.json()).data
    .dataset_id;

  const examplesResponse = await request.get(
    `/v1/datasets/${datasetId}/examples`
  );
  expect(examplesResponse.ok()).toBeTruthy();
  const examples: { id: string }[] = (await examplesResponse.json()).data
    .examples;

  const baseExperimentResponse = await request.post(
    `/v1/datasets/${datasetId}/experiments`,
    { data: { name: `base-exp-${uniqueSuffix}` } }
  );
  expect(baseExperimentResponse.ok()).toBeTruthy();
  const baseExperimentId: string = (await baseExperimentResponse.json()).data
    .id;

  const compareExperimentResponse = await request.post(
    `/v1/datasets/${datasetId}/experiments`,
    { data: { name: `compare-exp-${uniqueSuffix}` } }
  );
  expect(compareExperimentResponse.ok()).toBeTruthy();
  const compareExperimentId: string = (await compareExperimentResponse.json())
    .data.id;

  const startTime = "2026-01-01T00:00:00Z";
  const endTime = "2026-01-01T00:00:01Z";

  const createRunsForExperiment = async ({
    experimentId,
    labelPrefix,
  }: {
    experimentId: string;
    labelPrefix: string;
  }): Promise<string[]> => {
    const runIds: string[] = [];
    for (
      let exampleIndex = 0;
      exampleIndex < examples.length;
      exampleIndex += 1
    ) {
      const runResponse = await request.post(
        `/v1/experiments/${experimentId}/runs`,
        {
          data: {
            dataset_example_id: examples[exampleIndex].id,
            output: {
              answer: `${labelPrefix} response ${formatIndex(exampleIndex + 1)}`,
            },
            repetition_number: 1,
            start_time: startTime,
            end_time: endTime,
          },
        }
      );
      expect(runResponse.ok()).toBeTruthy();
      runIds.push((await runResponse.json()).data.id as string);
    }
    return runIds;
  };

  const baseRunIds = await createRunsForExperiment({
    experimentId: baseExperimentId,
    labelPrefix: "Base",
  });
  const compareRunIds = await createRunsForExperiment({
    experimentId: compareExperimentId,
    labelPrefix: "Compare",
  });

  for (
    let evaluatorIndex = 0;
    evaluatorIndex < EVALUATOR_COUNT;
    evaluatorIndex += 1
  ) {
    const evaluatorName = `evaluator_${formatIndex(evaluatorIndex + 1)}`;
    const targetIndices =
      evaluatorIndex === 0
        ? Array.from({ length: examples.length }, (_, rowIndex) => rowIndex)
        : [0];
    for (const rowIndex of targetIndices) {
      const [baseEvalResponse, compareEvalResponse] = await Promise.all([
        request.post("/v1/experiment_evaluations", {
          data: {
            experiment_run_id: baseRunIds[rowIndex],
            name: evaluatorName,
            annotator_kind: "CODE",
            start_time: startTime,
            end_time: endTime,
            result: { score: 0.6, label: "baseline" },
          },
        }),
        request.post("/v1/experiment_evaluations", {
          data: {
            experiment_run_id: compareRunIds[rowIndex],
            name: evaluatorName,
            annotator_kind: "CODE",
            start_time: startTime,
            end_time: endTime,
            result: { score: 0.85, label: "improved" },
          },
        }),
      ]);
      expect(baseEvalResponse.ok()).toBeTruthy();
      expect(compareEvalResponse.ok()).toBeTruthy();
    }
  }

  return { datasetId, baseExperimentId, compareExperimentId };
}

async function openCompareGrid({
  page,
  fixture,
}: {
  page: Page;
  fixture: CompareGridFixture;
}) {
  const searchParams = new URLSearchParams();
  searchParams.append("experimentId", fixture.baseExperimentId);
  searchParams.append("experimentId", fixture.compareExperimentId);
  await page.goto(
    `/datasets/${fixture.datasetId}/compare?${searchParams.toString()}`
  );
  const summaryRowGroup = page.getByTestId(
    "experiment-compare-aggregates-row-group"
  );
  await expect(summaryRowGroup).toBeVisible();
  await expect(summaryRowGroup.getByText("evaluator_24").first()).toBeVisible();
  return summaryRowGroup;
}

test.describe("Experiment Compare Grid with many evaluators", () => {
  let fixture: CompareGridFixture;

  test.beforeAll(async ({ request }) => {
    fixture = await createCompareGridFixture({ request });
  });

  test("scrolls past non-sticky evaluator summaries to example rows while keeping virtualizer scrollMargin aligned", async ({
    page,
  }) => {
    const summaryRowGroup = await openCompareGrid({ page, fixture });
    const table = summaryRowGroup.locator("xpath=ancestor::table[1]");
    const scrollContainer = table.locator("xpath=..");
    const thead = table.locator("thead");
    const dataRowGroup = table.locator("tbody").nth(1);

    const firstQuestionLocator = dataRowGroup
      .getByText(/Compare grid question \d+/)
      .first();
    await expect(firstQuestionLocator).toBeAttached();
    const firstCellText = await firstQuestionLocator.innerText();
    const firstQuestionMatch = firstCellText.match(/Compare grid question \d+/);
    expect(firstQuestionMatch).not.toBeNull();
    const firstQuestionLabel = firstQuestionMatch?.[0] ?? "";

    const metricsAfterSummaryScroll = await scrollContainer.evaluate(
      (container) => {
        const headerElement = container.querySelector("thead");
        const summaryElement = container.querySelector(
          'tbody[data-testid="experiment-compare-aggregates-row-group"]'
        );
        if (
          !(headerElement instanceof HTMLElement) ||
          !(summaryElement instanceof HTMLElement)
        ) {
          throw new Error("Expected table header and summary row group");
        }
        container.scrollTop = summaryElement.offsetHeight + 24;
        container.dispatchEvent(new Event("scroll"));
        const containerRect = container.getBoundingClientRect();
        const headerRect = headerElement.getBoundingClientRect();
        return {
          containerTop: containerRect.top,
          containerBottom: containerRect.bottom,
          headerTop: headerRect.top,
          headerBottom: headerRect.bottom,
          summaryBottom: summaryElement.getBoundingClientRect().bottom,
        };
      }
    );

    expect(
      Math.abs(
        metricsAfterSummaryScroll.headerTop -
          metricsAfterSummaryScroll.containerTop
      )
    ).toBeLessThanOrEqual(1);
    expect(metricsAfterSummaryScroll.summaryBottom).toBeLessThanOrEqual(
      metricsAfterSummaryScroll.headerBottom
    );

    const firstDataRowBox = await dataRowGroup
      .locator(":scope > tr")
      .first()
      .boundingBox();
    const theadBox = await thead.boundingBox();
    expect(firstDataRowBox).not.toBeNull();
    expect(theadBox).not.toBeNull();
    if (firstDataRowBox && theadBox) {
      expect(firstDataRowBox.y).toBeLessThan(
        metricsAfterSummaryScroll.containerBottom
      );
      expect(firstDataRowBox.y + firstDataRowBox.height).toBeGreaterThan(
        theadBox.y + theadBox.height + 40
      );
    }

    // At scrollTop = 6900 (6 * 1125 + 150), row index 5 is in view because the
    // ~689px summary block shifts data rows down by scrollMargin; without
    // scrollMargin, the virtualizer believes row index 6 is at the top and
    // unmounts row index 0 past its 5-row overscan window.
    await scrollContainer.evaluate((container) => {
      container.scrollTop = 6900;
      container.dispatchEvent(new Event("scroll"));
    });
    await expect(
      dataRowGroup.getByText(firstQuestionLabel).first()
    ).toBeAttached();

    await scrollContainer.evaluate((container) => {
      container.scrollTop = container.scrollHeight;
      container.dispatchEvent(new Event("scroll"));
    });
    const lastRenderedRow = dataRowGroup.locator(":scope > tr").nth(-2);
    await expect(lastRenderedRow).toBeVisible();
    const lastRowBox = await lastRenderedRow.boundingBox();
    expect(lastRowBox).not.toBeNull();
    if (lastRowBox && theadBox) {
      expect(lastRowBox.y + lastRowBox.height).toBeGreaterThan(
        theadBox.y + theadBox.height
      );
      expect(lastRowBox.y).toBeLessThan(
        metricsAfterSummaryScroll.containerBottom
      );
    }
  });

  test("clips the narrow reference output summary cell without intercepting adjacent experiment column hits", async ({
    page,
  }) => {
    const summaryRowGroup = await openCompareGrid({ page, fixture });

    const hitCheck = await summaryRowGroup.evaluate((summaryTbody) => {
      const summaryRow = summaryTbody.querySelector(":scope > tr");
      const cells = summaryRow
        ? Array.from(summaryRow.querySelectorAll(":scope > td"))
        : [];
      const referenceCell = cells[1];
      const baseExperimentCell = cells[2];
      const headerCell = summaryTbody
        .closest("table")
        ?.querySelector("thead th");
      if (
        !(summaryRow instanceof HTMLElement) ||
        !(referenceCell instanceof HTMLElement) ||
        !(baseExperimentCell instanceof HTMLElement) ||
        !(headerCell instanceof HTMLElement)
      ) {
        throw new Error("Expected summary cells and header cell");
      }
      const referenceRect = referenceCell.getBoundingClientRect();
      const referenceList = referenceCell.querySelector("ul");
      const baseRect = baseExperimentCell.getBoundingClientRect();
      const hitElement = document.elementFromPoint(
        baseRect.left + 12,
        baseRect.top + 24
      );
      return {
        referenceWidth: referenceRect.width,
        referenceUnclippedContentWidth: referenceList?.scrollWidth ?? 0,
        isHitInsideBaseCell:
          hitElement != null && baseExperimentCell.contains(hitElement),
        isHitInsideReferenceCell:
          hitElement != null && referenceCell.contains(hitElement),
        summaryBorderBottomColor:
          window.getComputedStyle(referenceCell).borderBottomColor,
        headerBorderBottomColor:
          window.getComputedStyle(headerCell).borderBottomColor,
      };
    });

    expect(hitCheck.referenceUnclippedContentWidth).toBeGreaterThan(
      hitCheck.referenceWidth
    );
    expect(hitCheck.isHitInsideBaseCell).toBe(true);
    expect(hitCheck.isHitInsideReferenceCell).toBe(false);
    expect(hitCheck.summaryBorderBottomColor).toBe(
      hitCheck.headerBorderBottomColor
    );
  });

  test("reveals keyboard-focused controls hidden under sticky thead without jumping scroll on mouse clicks", async ({
    page,
  }) => {
    const summaryRowGroup = await openCompareGrid({ page, fixture });
    const table = summaryRowGroup.locator("xpath=ancestor::table[1]");
    const scrollContainer = table.locator("xpath=..");
    const thead = table.locator("thead");

    const secondDelta = summaryRowGroup.getByRole("button", {
      name: /^evaluator_02 average/,
    });
    const thirdDelta = summaryRowGroup.getByRole("button", {
      name: /^evaluator_03 average/,
    });

    await scrollContainer.evaluate((container) => {
      container.scrollTop = 65;
      container.dispatchEvent(new Event("scroll"));
    });

    const initialTheadBox = await thead.boundingBox();
    const hiddenSecondDeltaBox = await secondDelta.boundingBox();
    expect(initialTheadBox).not.toBeNull();
    expect(hiddenSecondDeltaBox).not.toBeNull();
    if (initialTheadBox && hiddenSecondDeltaBox) {
      expect(hiddenSecondDeltaBox.y).toBeLessThan(
        initialTheadBox.y + initialTheadBox.height
      );
    }

    await thirdDelta.focus();
    await page.keyboard.press("Shift+Tab");
    await expect(secondDelta).toBeFocused();

    const revealedSecondDeltaBox = await secondDelta.boundingBox();
    const afterKeyboardTheadBox = await thead.boundingBox();
    expect(revealedSecondDeltaBox).not.toBeNull();
    expect(afterKeyboardTheadBox).not.toBeNull();
    if (revealedSecondDeltaBox && afterKeyboardTheadBox) {
      expect(revealedSecondDeltaBox.y).toBeGreaterThanOrEqual(
        afterKeyboardTheadBox.y + afterKeyboardTheadBox.height
      );
    }

    const firstAnnotationButton = table
      .locator("tbody")
      .nth(1)
      .getByRole("button", { name: /evaluator_01/ })
      .first();
    await expect(firstAnnotationButton).toBeAttached();

    const clippedClickTarget = await firstAnnotationButton.evaluate(
      (targetButton) => {
        const container = targetButton.closest("table")?.parentElement ?? null;
        if (!(container instanceof HTMLElement)) {
          throw new Error("Expected table scroll container");
        }
        const containerRect = container.getBoundingClientRect();
        const scrollportBottom = containerRect.top + container.clientHeight;
        const initialButtonRect = targetButton.getBoundingClientRect();
        const desiredTop = scrollportBottom - 10;
        container.scrollTop = Math.max(
          0,
          Math.round(container.scrollTop + (initialButtonRect.top - desiredTop))
        );
        const buttonRect = targetButton.getBoundingClientRect();
        if (
          buttonRect.top >= scrollportBottom - 2 ||
          buttonRect.bottom <= scrollportBottom + 2
        ) {
          throw new Error("Button did not straddle scrollport bottom edge");
        }
        return {
          clickX: buttonRect.left + buttonRect.width / 2,
          clickY: scrollportBottom - 4,
          scrollTopBeforeClick: container.scrollTop,
        };
      }
    );

    await page.mouse.click(
      clippedClickTarget.clickX,
      clippedClickTarget.clickY
    );
    await expect(firstAnnotationButton).toBeFocused();

    const scrollTopAfterMouseClick = await scrollContainer.evaluate(
      (container) => container.scrollTop
    );
    expect(scrollTopAfterMouseClick).toBe(
      clippedClickTarget.scrollTopBeforeClick
    );
  });
});
