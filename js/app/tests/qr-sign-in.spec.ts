import type { Browser, Page } from "@playwright/test";
import { expect, test } from "@playwright/test";

// Creating a sign-in request cancels the other requests of the same user, so
// each test signs in as a user of its own and can run in parallel with the
// others.
test.use({ storageState: { cookies: [], origins: [] } });

const DEVICE_CODE_GRANT_TYPE = "urn:ietf:params:oauth:grant-type:device_code";
const NEW_USER_INITIAL_PASSWORD = "initial-password";
const NEW_USER_PASSWORD = "qr-sign-in-password";

async function logIn({
  page,
  email,
  password,
}: {
  page: Page;
  email: string;
  password: string;
}) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Log In", exact: true }).click();
}

/**
 * Creates a user, signs the page in as that user, and returns the user's
 * email address.
 */
async function signInAsNewUser({
  page,
  browser,
  baseURL,
}: {
  page: Page;
  browser: Browser;
  baseURL: string | undefined;
}): Promise<string> {
  const username = `qr-${crypto.randomUUID()}`;
  const email = `${username}@localhost.com`;
  const adminContext = await browser.newContext({
    baseURL,
    storageState: "playwright/.auth/admin.json",
  });
  const createdUser = await adminContext.request.post("/v1/users", {
    data: {
      user: {
        email,
        username,
        role: "MEMBER",
        auth_method: "LOCAL",
        password: NEW_USER_INITIAL_PASSWORD,
      },
      send_welcome_email: false,
    },
  });
  expect(createdUser.status()).toBe(201);
  await adminContext.close();

  // A new user must replace the initial password at the first login.
  await logIn({ page, email, password: NEW_USER_INITIAL_PASSWORD });
  await page.waitForURL("**/reset-password");
  await page.getByLabel("Old Password").fill(NEW_USER_INITIAL_PASSWORD);
  await page.getByLabel("New Password").fill(NEW_USER_PASSWORD);
  await page.getByLabel("Confirm Password").fill(NEW_USER_PASSWORD);
  await page.getByRole("button", { name: "Reset Password" }).click();
  await page.waitForURL("**/login?message=password_reset");
  await logIn({ page, email, password: NEW_USER_PASSWORD });
  await page.waitForURL(/\/projects(\?|$)/);
  return email;
}

/**
 * Opens the account page, shows a QR code there, and returns the single-use
 * code it carries, which a scanning device would read from the QR code.
 */
async function showQrCode(page: Page): Promise<string> {
  await page.goto("/profile/account");
  return await openQrCodeDialog(page);
}

async function openQrCodeDialog(page: Page): Promise<string> {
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
    const email = await signInAsNewUser({ page, browser, baseURL });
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
    await expect(scanningPage.getByLabel("Email")).toHaveValue(email);
  });

  test("gives an application an OAuth2 grant after the number is approved", async ({
    page,
    browser,
    baseURL,
    request,
  }) => {
    const email = await signInAsNewUser({ page, browser, baseURL });
    const code = await showQrCode(page);

    // An application sends no cookies. It names its OAuth2 client when it
    // claims the request, and it redeems a device code at the token endpoint.
    const registration = await request.post("/oauth2/register", {
      data: {
        client_name: "Phoenix Mobile",
        redirect_uris: ["phoenixmobile://callback"],
        grant_types: [DEVICE_CODE_GRANT_TYPE, "refresh_token"],
      },
    });
    expect(registration.status()).toBe(201);
    const { client_id: clientId } = (await registration.json()) as {
      client_id: string;
    };
    const claim = await request.post("/auth/qr-sign-in/claim", {
      data: { code, client_id: clientId },
    });
    expect(claim.status()).toBe(200);
    const { confirmation_code: confirmationCode, device_code: deviceCode } =
      (await claim.json()) as {
        confirmation_code: string;
        device_code: string;
      };

    await expect(page.getByText("Application: Phoenix Mobile")).toBeVisible();
    // The application registered itself, so its name is shown as a claim.
    await expect(
      page.getByText("An unverified application asks for access")
    ).toBeVisible();
    await page
      .getByLabel("Number shown on the other device")
      .fill(confirmationCode);
    await page.getByRole("button", { name: "Approve sign-in" }).click();
    await expect(page.getByText("Sign-in approved")).toBeVisible();

    const token = await request.post("/oauth2/token", {
      form: {
        grant_type: DEVICE_CODE_GRANT_TYPE,
        device_code: deviceCode,
        client_id: clientId,
      },
    });
    expect(token.status()).toBe(200);
    const { access_token: accessToken } = (await token.json()) as {
      access_token: string;
    };
    const viewer = await request.post("/graphql", {
      data: { query: "{ viewer { email } }" },
      headers: { Authorization: `Bearer ${accessToken}` },
    });
    expect(await viewer.json()).toEqual({ data: { viewer: { email } } });
  });

  test("keeps waiting for approval when the server fails one time", async ({
    page,
    browser,
    baseURL,
  }) => {
    await signInAsNewUser({ page, browser, baseURL });
    const code = await showQrCode(page);
    const { scanningPage, confirmationCode } = await scanQrCode({
      browser,
      baseURL,
      code,
    });
    const failedRedeem = scanningPage.waitForResponse(
      (response) =>
        response.url().endsWith("/auth/qr-sign-in/redeem") &&
        response.status() === 503
    );
    await scanningPage.route(
      "**/auth/qr-sign-in/redeem",
      (route) => route.fulfill({ status: 503 }),
      { times: 1 }
    );
    await failedRedeem;

    await page
      .getByLabel("Number shown on the other device")
      .fill(confirmationCode);
    await page.getByRole("button", { name: "Approve sign-in" }).click();

    await scanningPage.waitForURL(/\/projects(\?|$)/);
  });

  test("stops asking the server after the device is signed in", async ({
    page,
    browser,
    baseURL,
  }) => {
    await signInAsNewUser({ page, browser, baseURL });
    const code = await showQrCode(page);
    const { scanningPage, confirmationCode } = await scanQrCode({
      browser,
      baseURL,
      code,
    });
    const redeemStatuses: number[] = [];
    scanningPage.on("response", (response) => {
      if (response.url().endsWith("/auth/qr-sign-in/redeem")) {
        redeemStatuses.push(response.status());
      }
    });
    // A slow load of the app keeps the sign-in page on screen for longer
    // than the poll interval.
    await scanningPage.route("**/*", async (route) => {
      if (route.request().resourceType() === "document") {
        await new Promise((resolve) => setTimeout(resolve, 5000));
      }
      await route.continue();
    });

    await page
      .getByLabel("Number shown on the other device")
      .fill(confirmationCode);
    await page.getByRole("button", { name: "Approve sign-in" }).click();

    await scanningPage.waitForURL(/\/projects(\?|$)/);
    expect(redeemStatuses.at(-1)).toBe(204);
  });

  test("cancels the request when the dialog is closed", async ({
    page,
    browser,
    baseURL,
  }) => {
    await signInAsNewUser({ page, browser, baseURL });
    const code = await showQrCode(page);
    const { scanningPage } = await scanQrCode({ browser, baseURL, code });
    await expect(page.getByText("A device scanned the code")).toBeVisible();

    await page.keyboard.press("Escape");

    await expect(scanningPage.getByText("Sign-in not completed")).toBeVisible();
  });

  test("cancels the request when the user denies it", async ({
    page,
    browser,
    baseURL,
  }) => {
    await signInAsNewUser({ page, browser, baseURL });
    const code = await showQrCode(page);
    const { scanningPage } = await scanQrCode({ browser, baseURL, code });

    await page.getByRole("button", { name: "Deny" }).click();

    await expect(page.getByText("You denied the request")).toBeVisible();
    await expect(scanningPage.getByText("Sign-in not completed")).toBeVisible();
  });

  test("cancels the request when the user leaves the page", async ({
    page,
    browser,
    baseURL,
  }) => {
    await signInAsNewUser({ page, browser, baseURL });
    // The menu opens the account page without a page load, so that the Back
    // button removes the dialog without a call to its close handler.
    await page.getByRole("button", { name: "Account" }).click();
    await page.getByRole("menuitem", { name: "Profile" }).click();
    const code = await openQrCodeDialog(page);
    const { scanningPage } = await scanQrCode({ browser, baseURL, code });
    await expect(page.getByText("A device scanned the code")).toBeVisible();

    await page.goBack();
    await page.waitForURL(/\/projects(\?|$)/);

    await expect(scanningPage.getByText("Sign-in not completed")).toBeVisible();
  });

  test("replaces the code with a new one when its display time ends", async ({
    page,
    browser,
    baseURL,
  }) => {
    await signInAsNewUser({ page, browser, baseURL });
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

  test("replaces the code soon after a replacement fails", async ({
    page,
    browser,
    baseURL,
  }) => {
    await signInAsNewUser({ page, browser, baseURL });
    await page.clock.install();
    await showQrCode(page);
    const qrCode = page.getByRole("img", {
      name: "QR code to sign in on another device",
    });
    const firstQrCodeMarkup = await qrCode.innerHTML();
    const isCodeReplacement = (url: string) =>
      /\/auth\/qr-sign-in\/requests\/\d+\/code$/.test(url);

    await page.route(
      (url) => isCodeReplacement(url.href),
      (route) => route.fulfill({ status: 502 }),
      { times: 1 }
    );
    const failedReplacement = page.waitForResponse(
      (response) =>
        isCodeReplacement(response.url()) && response.status() === 502
    );
    await page.clock.fastForward("00:20");
    await failedReplacement;

    const replacedCode = page.waitForResponse(
      (response) => isCodeReplacement(response.url()) && response.ok()
    );
    // The server expires the first code 10 seconds after its display time, so
    // the next attempt must not wait for another full display time.
    await expect
      .poll(async () => {
        await page.clock.fastForward("00:02");
        return await qrCode.innerHTML();
      })
      .not.toEqual(firstQrCodeMarkup);
    await replacedCode;
  });

  test("shows the number when the first claim request is lost", async ({
    page,
    browser,
    baseURL,
  }) => {
    await signInAsNewUser({ page, browser, baseURL });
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
    await signInAsNewUser({ page, browser, baseURL });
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
