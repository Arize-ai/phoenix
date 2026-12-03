import type { McpUiResourceCsp } from "@modelcontextprotocol/ext-apps/app-bridge";

/**
 * A CSP source an app may declare: an http(s) or ws(s) origin, optionally with
 * a leading `*.` subdomain wildcard and a port. Anything else, such as a CSP
 * keyword or a value that would end the directive, is dropped, because the
 * values come from the untrusted resource.
 */
const CSP_ORIGIN_PATTERN =
  /^(https?|wss?):\/\/(\*\.)?[a-z0-9-]+(\.[a-z0-9-]+)*(:[0-9]{1,5})?$/i;

/** The app's HTML and the CSP it declared, read from a `resources/read` result. */
export type McpAppDocument = {
  html: string;
  csp: McpUiResourceCsp;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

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
 * Read the app page out of an MCP `ReadResourceResult`: the first HTML item,
 * as text or a base64 blob, with the CSP from its `_meta.ui`. Returns `null`
 * when the result holds no HTML.
 */
export function getMcpAppDocument(
  readResourceResult: Record<string, unknown>
): McpAppDocument | null {
  const contents = readResourceResult.contents;
  if (!Array.isArray(contents)) {
    return null;
  }
  for (const content of contents) {
    if (!isRecord(content)) {
      continue;
    }
    const mimeType = content.mimeType;
    const isHtml =
      typeof mimeType === "string" && mimeType.startsWith("text/html");
    if (!isHtml) {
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
    const meta = isRecord(content._meta) ? content._meta : {};
    const ui = isRecord(meta.ui) ? meta.ui : {};
    const csp = isRecord(ui.csp) ? ui.csp : {};
    return {
      html,
      csp: {
        connectDomains: getStringArray(csp.connectDomains),
        resourceDomains: getStringArray(csp.resourceDomains),
        frameDomains: getStringArray(csp.frameDomains),
        baseUriDomains: getStringArray(csp.baseUriDomains),
      },
    };
  }
  return null;
}

function getCspSources(domains: string[] | undefined): string[] {
  return (domains ?? []).filter((domain) => CSP_ORIGIN_PATTERN.test(domain));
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
 * directives.
 * @param csp - the CSP the resource declared
 */
export function buildMcpAppContentSecurityPolicy(
  csp: McpUiResourceCsp
): string {
  const resourceSources = getCspSources(csp.resourceDomains);
  return [
    "default-src 'none'",
    `script-src 'unsafe-inline' ${resourceSources.join(" ")}`.trim(),
    `style-src 'unsafe-inline' ${resourceSources.join(" ")}`.trim(),
    `img-src data: blob: ${resourceSources.join(" ")}`.trim(),
    `font-src data: ${resourceSources.join(" ")}`.trim(),
    `media-src data: blob: ${resourceSources.join(" ")}`.trim(),
    buildDirective({
      name: "connect-src",
      sources: getCspSources(csp.connectDomains),
    }),
    buildDirective({
      name: "frame-src",
      sources: getCspSources(csp.frameDomains),
    }),
    buildDirective({
      name: "base-uri",
      sources: getCspSources(csp.baseUriDomains),
    }),
    "form-action 'none'",
    "object-src 'none'",
  ].join("; ");
}

function escapeHtmlAttribute(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

/**
 * Build the `srcdoc` for an app's iframe. The CSP `<meta>` comes before any of
 * the page's own markup, so it governs every script the page runs; the
 * page's own doctype after it is ignored, and the leading one keeps the
 * document in standards mode.
 * @param params.document - the app page and its declared CSP
 */
export function buildMcpAppSrcDoc({
  document,
}: {
  document: McpAppDocument;
}): string {
  const policy = escapeHtmlAttribute(
    buildMcpAppContentSecurityPolicy(document.csp)
  );
  return `<!DOCTYPE html><meta http-equiv="Content-Security-Policy" content="${policy}">${document.html}`;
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
