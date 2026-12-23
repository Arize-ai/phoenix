import { expect, test } from "@playwright/test";

function consentUrl(overrides: Record<string, string> = {}) {
  const params = new URLSearchParams({
    response_type: "code",
    client_id: "phoenix-cli",
    redirect_uri: "http://127.0.0.1:53211/callback",
    state: "test-state-1234567890",
    code_challenge: "test-code-challenge",
    code_challenge_method: "S256",
    ...overrides,
  });
  return `/oauth2/consent?${params.toString()}`;
}

test.describe("OAuth2 consent", () => {
  test("shows access breadth and loopback provenance copy", async ({
    page,
  }) => {
    await page.goto(consentUrl());

    await expect(
      page.getByRole("heading", { name: "Connect Phoenix CLI" })
    ).toBeVisible();
    await expect(page.getByText("to your Phoenix workspace")).toBeVisible();
    await expect(page.getByText("View your data")).toBeVisible();
    await expect(page.getByText("with your permissions")).toBeVisible();
    await expect(
      page.getByText("Only approve if you started this request")
    ).toBeVisible();
    await expect(page.getByText("127.0.0.1:53211")).toBeVisible();
    await expect(page.getByText("this machine")).toBeVisible();
  });

  test("shows private-use scheme redirects as local applications", async ({
    page,
  }) => {
    const redirectUri = "cursor://anysphere.cursor-mcp/oauth/callback";
    const registration = await page.request.post("/oauth2/register", {
      data: { client_name: "Cursor", redirect_uris: [redirectUri] },
    });
    expect(registration.status()).toBe(201);
    const { client_id: clientId } = await registration.json();

    await page.goto(
      consentUrl({ client_id: clientId, redirect_uri: redirectUri })
    );

    await expect(
      page.getByRole("heading", { name: "Connect Cursor" })
    ).toBeVisible();
    await expect(page.getByText("an application on this device")).toBeVisible();
    await expect(page.getByText(redirectUri)).toBeVisible();
    await expect(page.getByText(clientId)).toBeVisible();
  });

  test("ignores a client name and first-party flag forged in the URL", async ({
    page,
  }) => {
    const redirectUri = "https://dashboards.example.com/oauth/callback";
    const registration = await page.request.post("/oauth2/register", {
      data: { client_name: "Acme Dashboards", redirect_uris: [redirectUri] },
    });
    expect(registration.status()).toBe(201);
    const { client_id: clientId } = await registration.json();

    await page.goto(
      consentUrl({
        client_id: clientId,
        redirect_uri: redirectUri,
        client_name: "Phoenix CLI",
        is_first_party: "true",
      })
    );

    await expect(
      page.getByRole("heading", { name: "Connect Acme Dashboards" })
    ).toBeVisible();
    await expect(page.getByText("Phoenix CLI")).toHaveCount(0);
    await expect(page.getByText(clientId)).toBeVisible();
    await expect(page.getByText("dashboards.example.com")).toBeVisible();
  });

  test("blocks approval for a client ID the server does not know", async ({
    page,
  }) => {
    await page.goto(
      consentUrl({
        client_id: "px_dcr_doesnotexist",
        client_name: "Phoenix CLI",
      })
    );

    await expect(
      page.getByRole("heading", { name: "Unknown application" })
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Approve access" })
    ).toBeDisabled();
  });
});
