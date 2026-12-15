import type { Meta, StoryObj } from "@storybook/react";

import { AuthCard } from "@phoenix/pages/auth/AuthLayout";
import { OAuth2ConsentCard } from "@phoenix/pages/auth/OAuth2ConsentCard";

/**
 * The OAuth2 consent ("handoff") card shown when an application asks for
 * access to the user's Phoenix workspace, framed in the auth page card.
 */
const meta: Meta<typeof OAuth2ConsentCard> = {
  title: "Domains/Auth/OAuth2 Consent Card",
  tags: ["updated", "complete", "unreviewed"],
  component: OAuth2ConsentCard,
  parameters: {
    layout: "centered",
    controls: { expanded: true },
  },
  args: {
    clientName: "Phoenix CLI",
    clientId: "phoenix-cli",
    signedInAs: "testuser@arize.com",
    redirectUri: "http://127.0.0.1:50616/callback",
    errorMessage: null,
    isMissingRequiredParams: false,
    isSubmitting: false,
    onApprove: () => {},
    onCancel: () => {},
  },
  decorators: [
    (Story) => (
      <AuthCard>
        <Story />
      </AuthCard>
    ),
  ],
};

export default meta;

type Story = StoryObj<typeof OAuth2ConsentCard>;

/**
 * CLI login over a loopback redirect — the common `px auth login` handoff.
 */
export const Default: Story = {};

/**
 * A client registered via dynamic client registration, redirecting to a
 * hosted https callback.
 */
export const HostedRedirect: Story = {
  args: {
    clientName: "Acme Dashboards",
    clientId: "px_dcr_abc1234567890",
    redirectUri: "https://dashboards.acme.dev/oauth/callback",
  },
};

/**
 * A client using a private-use URI scheme — an app installed
 * on the user's device (e.g. an IDE).
 */
export const PrivateUseRedirect: Story = {
  args: {
    clientName: "Cursor",
    clientId: "px_dcr_9f8e7d6c5b4a",
    redirectUri: "cursor://anysphere.cursor-mcp/oauth/callback",
  },
};

/**
 * The server has no client registered under the client ID in the URL, so the
 * actions are disabled.
 */
export const UnknownClient: Story = {
  args: {
    clientName: null,
    clientId: "px_dcr_doesnotexist",
  },
};

/**
 * The authorization decision failed server-side.
 */
export const WithError: Story = {
  args: {
    errorMessage: "Phoenix could not complete this authorization request.",
  },
};

/**
 * The authorize URL is malformed — required parameters such as the client ID
 * and redirect URI are missing, so the actions are disabled.
 */
export const MissingRequiredParams: Story = {
  args: {
    clientName: null,
    clientId: null,
    redirectUri: null,
    isMissingRequiredParams: true,
  },
};

/**
 * A decision is in flight.
 */
export const Submitting: Story = {
  args: {
    isSubmitting: true,
  },
};

/** The Overview card picture. See `stories/_meta/thumbnail.ts`. */
export const Thumbnail: Story = {
  ...Default,
  tags: ["!dev", "!autodocs"],
  // The auth card is a full page surface.
  parameters: { thumbnail: { scale: 0.33 } },
};
