import type { Page, Request } from "@playwright/test";

/**
 * Resolves once no GraphQL request has been in flight for half a second.
 * Playwright's "networkidle" load state belongs to a document navigation, so
 * after an in-app history move it is already satisfied; this watches the
 * requests themselves. Call it before the action whose requests it should see.
 *
 * Only requests seen starting are counted: a request already in flight when
 * this attaches, such as a page's background refresh, finishes on its own
 * time and must not drive the count below zero, which would never settle.
 */
export function waitForGraphQLToSettle(page: Page): Promise<void> {
  const isGraphQL = (request: Request) => request.url().includes("/graphql");
  return new Promise((resolve, reject) => {
    const inFlight = new Set<Request>();
    let quiet: NodeJS.Timeout | undefined;
    const deadline = setTimeout(() => {
      stop();
      reject(new Error("GraphQL requests did not settle within 30s"));
    }, 30_000);
    const stop = () => {
      clearTimeout(quiet);
      clearTimeout(deadline);
      page.off("request", onRequest);
      page.off("requestfinished", onSettled);
      page.off("requestfailed", onSettled);
    };
    const armQuiet = () => {
      clearTimeout(quiet);
      if (inFlight.size === 0) {
        quiet = setTimeout(() => {
          stop();
          resolve();
        }, 500);
      }
    };
    const onRequest = (request: Request) => {
      if (isGraphQL(request)) {
        inFlight.add(request);
        clearTimeout(quiet);
      }
    };
    const onSettled = (request: Request) => {
      if (inFlight.delete(request)) {
        armQuiet();
      }
    };
    page.on("request", onRequest);
    page.on("requestfinished", onSettled);
    page.on("requestfailed", onSettled);
    armQuiet();
  });
}
