import type {
  McpUiStyles,
  McpUiStyleVariableKey,
} from "@modelcontextprotocol/ext-apps/app-bridge";

/**
 * The Phoenix design token each MCP Apps style variable takes its value from.
 * Variables without a close Phoenix equivalent are left for the app's own
 * fallback. So are the font families: the app's frame can't load Phoenix's
 * fonts, so naming them would drop the app to a generic font.
 */
const PHOENIX_TOKEN_BY_STYLE_VARIABLE: Partial<
  Record<McpUiStyleVariableKey, string>
> = {
  "--color-background-primary": "--tool-call-background-color",
  "--color-background-secondary": "--global-color-gray-200",
  "--color-background-tertiary": "--global-color-gray-300",
  "--color-background-inverse": "--global-color-gray-900",
  "--color-background-danger": "--global-color-danger-100",
  "--color-background-success": "--global-color-success-100",
  "--color-text-primary": "--global-text-color-900",
  "--color-text-secondary": "--global-text-color-700",
  "--color-text-tertiary": "--global-text-color-500",
  "--color-text-disabled": "--global-text-color-300",
  "--color-text-inverse": "--global-color-gray-50",
  "--color-text-danger": "--global-color-danger",
  "--color-text-success": "--global-color-success",
  "--color-text-warning": "--global-color-warning",
  "--color-text-info": "--global-color-info",
  "--color-border-primary": "--global-border-color-default",
  "--color-border-secondary": "--global-color-gray-300",
  "--color-border-danger": "--global-color-danger",
  "--color-border-success": "--global-color-success",
  "--color-border-warning": "--global-color-warning",
  "--color-border-info": "--global-color-info",
  "--font-text-xs-size": "--global-font-size-xs",
  "--font-text-sm-size": "--global-font-size-s",
  "--font-text-md-size": "--global-font-size-m",
  "--font-text-lg-size": "--global-font-size-l",
  "--border-radius-xs": "--global-rounding-xsmall",
  "--border-radius-sm": "--global-rounding-small",
  "--border-radius-md": "--global-rounding-medium",
  "--border-radius-lg": "--global-rounding-large",
  "--border-radius-full": "--global-rounding-full",
  "--border-width-regular": "--global-border-size-thin",
};

/**
 * Build the MCP Apps style variables from Phoenix's design tokens, so an app
 * can match the PXI chat it renders in. The app runs in a separate document
 * that can't read Phoenix's CSS, so each token is sent as its resolved value.
 * @param params.getTokenValue - returns a token's resolved value, or an empty
 * string when it isn't defined
 */
export function getMcpAppStyleVariables({
  getTokenValue,
}: {
  getTokenValue: (token: string) => string;
}): McpUiStyles {
  const styleVariables: Partial<McpUiStyles> = {};
  for (const [styleVariable, token] of Object.entries(
    PHOENIX_TOKEN_BY_STYLE_VARIABLE
  )) {
    const value = getTokenValue(token).trim();
    if (value) {
      styleVariables[styleVariable as McpUiStyleVariableKey] = value;
    }
  }
  return styleVariables as McpUiStyles;
}
