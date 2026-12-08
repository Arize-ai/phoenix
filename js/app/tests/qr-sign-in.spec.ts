import type { Browser, Page } from "@playwright/test";
import { expect, test } from "@playwright/test";

/**
 * Shows a QR code on the signed-in page and returns the single-use code it
 * carries, which a scanning device would read from the QR code.
 */
async function showQrCode(page: Page): Promise<string> {
  await page.goto("/profile/account");
  const createdRequest = page.waitForResponse(
    (response) =>
      response.url().endsWith("/auth/qr-sign-in/requests") &&
      response.request().method() === "POST"
  );
  await page.getByRole("button", { name: "Show QR code" }).click();
  const { code } = (await (await createdRequest).json()) as { code: string };
  await expect(
    page.getByRole("img", { name: "QR code to sign in on another device" })
  ).toBeVisible();
  return code;
}

/**
 * Opens the scanned sign-in link on a device that is not signed in, and
 * returns its page and the number it shows.
 */
async function scanQrCode({
  browser,
  baseURL,
  code,
  failFirstClaim = false,
}: {
  browser: Browser;
  baseURL: string | undefined;
  code: string;
  /** Drops the first claim request, as a stale connection on a phone does. */
  failFirstClaim?: boolean;
}): Promise<{ scanningPage: Page; confirmationCode: string }> {
  const scanningDevice = await browser.newContext({
    baseURL,
    storageState: { cookies: [], origins: [] },
  });
  const scanningPage = await scanningDevice.newPage();
  if (failFirstClaim) {
    await scanningPage.route(
      "**/auth/qr-sign-in/claim",
      (route) => route.abort("connectionreset"),
      { times: 1 }
    );
  }
  await scanningPage.goto(`/qr-sign-in#${code}`);
  await scanningPage.getByRole("button", { name: "Continue" }).click();
  const confirmationCode = await scanningPage
    .getByTestId("qr-sign-in-confirmation-code")
    .innerText();
  return { scanningPage, confirmationCode };
}

test.describe("QR code sign-in", () => {
  test("signs in the scanning device after the number is approved", async ({
    page,
    browser,
    baseURL,
  }) => {
    const code = await showQrCode(page);
    const { scanningPage, confirmationCode } = await scanQrCode({
      browser,
      baseURL,
      code,
    });
    // The code is removed from the address bar once the page has read it.
    await expect(scanningPage).toHaveURL(/\/qr-sign-in$/);

    await page
      .getByLabel("Number shown on the other device")
      .fill(confirmationCode);
    await page.getByRole("button", { name: "Approve sign-in" }).click();
    await expect(page.getByText("Sign-in approved")).toBeVisible();

    await scanningPage.waitForURL(/\/projects(\?|$)/);
    await scanningPage.goto("/profile/account");
    await expect(scanningPage.getByLabel("Email")).toHaveValue(
      "admin@localhost"
    );
  });

  test("replaces the code with a new one when its display time ends", async ({
    page,
  }) => {
    await page.clock.install();
    await showQrCode(page);
    const qrCode = page.getByRole("img", {
      name: "QR code to sign in on another device",
    });
    const firstQrCodeMarkup = await qrCode.innerHTML();

    const replacedCode = page.waitForResponse(
      (response) =>
        /\/auth\/qr-sign-in\/requests\/\d+\/code$/.test(response.url()) &&
        response.ok()
    );
    await page.clock.fastForward("00:20");
    await replacedCode;

    await expect.poll(() => qrCode.innerHTML()).not.toEqual(firstQrCodeMarkup);
  });

  test("shows the number when the first claim request is lost", async ({
    page,
    browser,
    baseURL,
  }) => {
    const code = await showQrCode(page);
    const { confirmationCode } = await scanQrCode({
      browser,
      baseURL,
      code,
      failFirstClaim: true,
    });
    expect(confirmationCode).toMatch(/^\d{2}$/);
  });

  test("does not sign in the scanning device when the number is wrong", async ({
    page,
    browser,
    baseURL,
  }) => {
    const code = await showQrCode(page);
    const { scanningPage, confirmationCode } = await scanQrCode({
      browser,
      baseURL,
      code,
    });
    const wrongConfirmationCode = String(
      (Number(confirmationCode) + 1) % 100
    ).padStart(2, "0");

    await page
      .getByLabel("Number shown on the other device")
      .fill(wrongConfirmationCode);
    await page.getByRole("button", { name: "Approve sign-in" }).click();

    await expect(page.getByText("Sign-in not completed")).toBeVisible();
    await expect(scanningPage.getByText("Sign-in not completed")).toBeVisible();
    await scanningPage.goto("/profile/account");
    await scanningPage.waitForURL(/\/login/);
  });
});
