import type { McpUiResourceCsp } from "@modelcontextprotocol/ext-apps/app-bridge";
import escape from "lodash/escape";

import { isPlainObject } from "@phoenix/utils/jsonUtils";

/**
 * A CSP source an app may declare: an http(s) or ws(s) origin, optionally with
 * a leading `*.` subdomain wildcard and a port. Anything else, such as a CSP
 * keyword or a value that would end the directive, is dropped, because the
 * values come from the untrusted resource.
 */
const CSP_ORIGIN_PATTERN =
  /^(https?|wss?):\/\/(\*\.)?[a-z0-9-]+(\.[a-z0-9-]+)*(:[0-9]{1,5})?$/i;

/**
 * The `sandbox` value of both frames an app runs in. There is no
 * `allow-same-origin`, so the page runs in an opaque origin: it can't read
 * Phoenix's cookies, storage or DOM, and reaches Phoenix only over the
 * bridge. `allow-forms` lets the page handle submit events; its CSP's
 * `form-action 'none'` still stops a form from navigating anywhere.
 */
export const MCP_APP_FRAME_SANDBOX = "allow-scripts allow-forms";

const MCP_APP_MIME_TYPE = "text/html";
const MCP_APP_MIME_PROFILE = "profile=mcp-app";

/**
 * Whether a resource's MIME type is the MCP Apps one,
 * `text/html;profile=mcp-app`, whatever its case, spacing and other
 * parameters.
 */
function isMcpAppMimeType(mimeType: unknown): boolean {
  if (typeof mimeType !== "string") {
    return false;
  }
  const [type, ...parameters] = mimeType
    .split(";")
    .map((segment) => segment.trim().toLowerCase());
  return (
    type === MCP_APP_MIME_TYPE && parameters.includes(MCP_APP_MIME_PROFILE)
  );
}

/** The app's HTML and the CSP it declared, read from a `resources/read` result. */
export type McpAppDocument = {
  html: string;
  csp: McpUiResourceCsp;
};

function getStringArray(value: unknown): string[] {
  return Array.isArray(value)
    ? value.filter((item): item is string => typeof item === "string")
    : [];
}

function decodeBase64Text(blob: string): string {
  const bytes = Uint8Array.from(atob(blob), (char) => char.charCodeAt(0));
  return new TextDecoder().decode(bytes);
}

/**
 * Read the app page out of an MCP `ReadResourceResult`: the first
 * `text/html;profile=mcp-app` item, as text or a base64 blob, with the CSP
 * from its `_meta.ui`. Returns `null` when the result holds no app page.
 */
export function getMcpAppDocument(
  readResourceResult: Record<string, unknown>
): McpAppDocument | null {
  const contents = readResourceResult.contents;
  if (!Array.isArray(contents)) {
    return null;
  }
  for (const content of contents) {
    if (!isPlainObject(content)) {
      continue;
    }
    if (!isMcpAppMimeType(content.mimeType)) {
      continue;
    }
    const html =
      typeof content.text === "string"
        ? content.text
        : typeof content.blob === "string"
          ? decodeBase64Text(content.blob)
          : null;
    if (html === null) {
      continue;
    }
    const meta = isPlainObject(content._meta) ? content._meta : {};
    const ui = isPlainObject(meta.ui) ? meta.ui : {};
    const csp = isPlainObject(ui.csp) ? ui.csp : {};
    return {
      html,
      csp: {
        connectDomains: getCspSources(csp.connectDomains),
        resourceDomains: getCspSources(csp.resourceDomains),
        baseUriDomains: getCspSources(csp.baseUriDomains),
      },
    };
  }
  return null;
}

function getCspSources(domains: unknown): string[] {
  return getStringArray(domains).filter((domain) =>
    CSP_ORIGIN_PATTERN.test(domain)
  );
}

function buildDirective({
  name,
  sources,
}: {
  name: string;
  sources: string[];
}): string {
  return `${name} ${sources.length > 0 ? sources.join(" ") : "'none'"}`;
}

/**
 * Build the Content-Security-Policy an app page runs under. By default the
 * page may run its own inline scripts and styles and load nothing from the
 * network; the origins it declares in `_meta.ui.csp` open only the matching
 * directives. The frame origins it declares (`frameDomains`) are not
 * honored: see `buildMcpAppSandboxProxySrcDoc`.
 * @param csp - the CSP the resource declared
 */
export function buildMcpAppContentSecurityPolicy(
  csp: McpUiResourceCsp
): string {
  const resourceSources = getCspSources(csp.resourceDomains);
  const directives: Array<[name: string, sources: string[]]> = [
    ["default-src", []],
    ["script-src", ["'unsafe-inline'", ...resourceSources]],
    ["style-src", ["'unsafe-inline'", ...resourceSources]],
    ["img-src", ["data:", "blob:", ...resourceSources]],
    ["font-src", ["data:", ...resourceSources]],
    ["media-src", ["data:", "blob:", ...resourceSources]],
    ["connect-src", getCspSources(csp.connectDomains)],
    ["frame-src", []],
    ["base-uri", getCspSources(csp.baseUriDomains)],
    ["form-action", []],
    ["object-src", []],
  ];
  return directives
    .map(([name, sources]) => buildDirective({ name, sources }))
    .join("; ");
}

/**
 * The color scheme an app's frames are created with. A frame's background is
 * see-through only while its page and the element that embeds it use the same
 * scheme; otherwise the browser paints an opaque canvas behind the page, which
 * shows as a white box around an app in a dark chat.
 */
export type McpAppColorScheme = "light" | "dark";

/**
 * Build the `srcdoc` for an app's iframe. The CSP `<meta>` comes before any of
 * the page's own markup, so it governs every script the page runs; the
 * page's own doctype after it is ignored, and the leading one keeps the
 * document in standards mode.
 *
 * The page starts in the chat's color scheme, so its canvas is see-through
 * and its unstyled text is legible on the chat's background. A page that
 * declares its own scheme overrides this one and gets that scheme's canvas.
 * @param params.document - the app page and its declared CSP
 * @param params.colorScheme - the chat's color scheme when the app loads
 */
export function buildMcpAppSrcDoc({
  document,
  colorScheme,
}: {
  document: McpAppDocument;
  colorScheme: McpAppColorScheme;
}): string {
  const policy = escape(buildMcpAppContentSecurityPolicy(document.csp));
  return `<!DOCTYPE html><meta http-equiv="Content-Security-Policy" content="${policy}"><meta name="color-scheme" content="${colorScheme}">${document.html}`;
}

const buildSandboxProxyScript = (colorScheme: McpAppColorScheme) => `(() => {
  const SANDBOX_METHOD_PREFIX = "ui/notifications/sandbox-";
  let appFrame = null;
  addEventListener("message", (event) => {
    const message = event.data;
    if (event.source === parent) {
      if (message && message.method === SANDBOX_METHOD_PREFIX + "resource-ready") {
        if (appFrame || !message.params || typeof message.params.html !== "string") {
          return;
        }
        appFrame = document.createElement("iframe");
        appFrame.setAttribute("sandbox", ${JSON.stringify(MCP_APP_FRAME_SANDBOX)});
        appFrame.setAttribute("referrerpolicy", "no-referrer");
        appFrame.style.colorScheme = ${JSON.stringify(colorScheme)};
        appFrame.srcdoc = message.params.html;
        document.body.appendChild(appFrame);
        return;
      }
      if (appFrame && appFrame.contentWindow) {
        appFrame.contentWindow.postMessage(message, "*");
      }
      return;
    }
    const isFromApp = appFrame && event.source === appFrame.contentWindow;
    const isSandboxMessage =
      message && typeof message.method === "string" &&
      message.method.startsWith(SANDBOX_METHOD_PREFIX);
    if (isFromApp && !isSandboxMessage) {
      parent.postMessage(message, "*");
    }
  });
  parent.postMessage(
    { jsonrpc: "2.0", method: SANDBOX_METHOD_PREFIX + "proxy-ready", params: {} },
    "*"
  );
})();`;

/**
 * Build the `srcdoc` of the sandbox proxy (SEP-1865), the frame Phoenix
 * writes that sits between the chat and the app's own frame. A page can
 * always navigate its own frame, and no CSP of its own stops that, so a
 * single frame lets an app send what it read to any URL and hands the bridge
 * to whatever page loads there. A frame's navigations are checked against
 * its parent's `frame-src`, so the proxy's `frame-src 'none'` keeps the app's
 * frame on the app page.
 *
 * The frame origins an app declares (`frameDomains`) are not honored. A page
 * on such an origin would run without the app's policy and still hold the
 * bridge, and the declaration comes from the untrusted resource. The app's
 * frame inherits this policy, so the app can't embed other pages either.
 *
 * The proxy's policy has only `frame-src`: a `srcdoc` child inherits its
 * parent's policy, so anything more would also restrict the app. The proxy
 * relays messages between Phoenix and the app's frame, and takes the app
 * page only from Phoenix.
 * @param params.colorScheme - the chat's color scheme when the app loads,
 *   which the proxy and the app's frame both use
 */
export function buildMcpAppSandboxProxySrcDoc({
  colorScheme,
}: {
  colorScheme: McpAppColorScheme;
}): string {
  const policy = "frame-src 'none'";
  return [
    "<!DOCTYPE html>",
    `<meta http-equiv="Content-Security-Policy" content="${policy}">`,
    `<meta name="color-scheme" content="${colorScheme}">`,
    "<style>html,body{margin:0;height:100%;overflow:hidden;background:transparent}iframe{display:block;width:100%;height:100%;border:0}</style>",
    `<body><script>${buildSandboxProxyScript(colorScheme)}</script></body>`,
  ].join("");
}

/** Whether a link an app asks the host to open may be opened. */
export function isOpenableMcpAppLink(url: string): boolean {
  try {
    const protocol = new URL(url).protocol;
    return protocol === "https:" || protocol === "http:";
  } catch {
    return false;
  }
}
