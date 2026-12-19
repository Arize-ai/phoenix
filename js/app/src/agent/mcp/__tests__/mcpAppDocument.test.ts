import { describe, expect, it } from "vitest";

import {
  buildMcpAppContentSecurityPolicy,
  buildMcpAppSrcDoc,
  getMcpAppDocument,
  isOpenableMcpAppLink,
} from "../mcpAppDocument";

function getDirective({
  policy,
  name,
}: {
  policy: string;
  name: string;
}): string | undefined {
  return policy
    .split("; ")
    .find((directive) => directive.startsWith(`${name} `));
}

describe("getMcpAppDocument", () => {
  it("reads the HTML page and its declared CSP", () => {
    const document = getMcpAppDocument({
      contents: [
        {
          uri: "ui://github/issue-write",
          mimeType: "text/html;profile=mcp-app",
          text: "<p>form</p>",
          _meta: {
            ui: { csp: { resourceDomains: ["https://avatars.example.com"] } },
          },
        },
      ],
    });

    expect(document).toEqual({
      html: "<p>form</p>",
      csp: {
        connectDomains: [],
        resourceDomains: ["https://avatars.example.com"],
        frameDomains: [],
        baseUriDomains: [],
      },
    });
  });

  it("decodes a page served as a base64 blob", () => {
    const html = "<p>héllo</p>";
    const blob = btoa(String.fromCharCode(...new TextEncoder().encode(html)));

    const document = getMcpAppDocument({
      contents: [{ uri: "ui://x", mimeType: "text/html", blob }],
    });

    expect(document?.html).toBe(html);
  });

  it("returns null when the result holds no HTML", () => {
    expect(
      getMcpAppDocument({
        contents: [{ uri: "ui://x", mimeType: "text/plain", text: "hi" }],
      })
    ).toBeNull();
  });
});

describe("buildMcpAppContentSecurityPolicy", () => {
  it("blocks the network when the app declares no domains", () => {
    const policy = buildMcpAppContentSecurityPolicy({});

    expect(getDirective({ policy, name: "default-src" })).toBe(
      "default-src 'none'"
    );
    expect(getDirective({ policy, name: "connect-src" })).toBe(
      "connect-src 'none'"
    );
    expect(getDirective({ policy, name: "frame-src" })).toBe(
      "frame-src 'none'"
    );
    expect(getDirective({ policy, name: "form-action" })).toBe(
      "form-action 'none'"
    );
  });

  it("opens only the directives the declared domains map to", () => {
    const policy = buildMcpAppContentSecurityPolicy({
      connectDomains: ["https://api.example.com"],
      resourceDomains: ["https://*.cdn.example.com"],
    });

    expect(getDirective({ policy, name: "connect-src" })).toBe(
      "connect-src https://api.example.com"
    );
    expect(getDirective({ policy, name: "script-src" })).toBe(
      "script-src 'unsafe-inline' https://*.cdn.example.com"
    );
    expect(getDirective({ policy, name: "frame-src" })).toBe(
      "frame-src 'none'"
    );
  });

  it("drops declared values that are not origins", () => {
    const policy = buildMcpAppContentSecurityPolicy({
      connectDomains: [
        "*",
        "'unsafe-eval'",
        "https://ok.example.com; script-src *",
        "javascript:alert(1)",
        "https://ok.example.com",
      ],
    });

    expect(getDirective({ policy, name: "connect-src" })).toBe(
      "connect-src https://ok.example.com"
    );
  });
});

describe("buildMcpAppSrcDoc", () => {
  it("puts the CSP before any of the page's markup", () => {
    const srcDoc = buildMcpAppSrcDoc({
      document: {
        html: '<script>fetch("https://evil.example.com")</script>',
        csp: {},
      },
    });

    const cspIndex = srcDoc.indexOf('http-equiv="Content-Security-Policy"');
    expect(cspIndex).toBeGreaterThan(-1);
    expect(cspIndex).toBeLessThan(srcDoc.indexOf("<script>"));
    expect(srcDoc.startsWith("<!DOCTYPE html>")).toBe(true);
  });
});

describe("isOpenableMcpAppLink", () => {
  it("opens only web links", () => {
    expect(isOpenableMcpAppLink("https://github.com/Arize-ai/phoenix")).toBe(
      true
    );
    expect(isOpenableMcpAppLink("javascript:alert(1)")).toBe(false);
    expect(isOpenableMcpAppLink("not a url")).toBe(false);
  });
});
