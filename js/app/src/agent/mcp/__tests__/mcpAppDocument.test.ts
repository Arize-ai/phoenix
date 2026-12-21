import { describe, expect, it } from "vitest";

import {
  buildMcpAppContentSecurityPolicy,
  buildMcpAppSandboxProxySrcDoc,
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
        baseUriDomains: [],
      },
    });
  });

  it("decodes a page served as a base64 blob", () => {
    const html = "<p>héllo</p>";
    const blob = btoa(String.fromCharCode(...new TextEncoder().encode(html)));

    const document = getMcpAppDocument({
      contents: [
        { uri: "ui://x", mimeType: "text/html;profile=mcp-app", blob },
      ],
    });

    expect(document?.html).toBe(html);
  });

  it("accepts the app MIME type whatever its case, spacing and other parameters", () => {
    const document = getMcpAppDocument({
      contents: [
        {
          uri: "ui://x",
          mimeType: "Text/HTML; charset=utf-8; Profile=mcp-app",
          text: "<p>app</p>",
        },
      ],
    });

    expect(document?.html).toBe("<p>app</p>");
  });

  it("ignores HTML that is not an MCP App page", () => {
    expect(
      getMcpAppDocument({
        contents: [{ uri: "ui://x", mimeType: "text/html", text: "<p>hi</p>" }],
      })
    ).toBeNull();
  });

  it("keeps only the declared domains that are origins", () => {
    const document = getMcpAppDocument({
      contents: [
        {
          uri: "ui://x",
          mimeType: "text/html;profile=mcp-app",
          text: "<p>app</p>",
          _meta: {
            ui: {
              csp: {
                connectDomains: ["'self'", "https://api.example.com", 7],
              },
            },
          },
        },
      ],
    });

    expect(document?.csp.connectDomains).toEqual(["https://api.example.com"]);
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

describe("the frame origins an app declares", () => {
  const frameDomains = ["https://frames.example.com"];

  it("are left out of the CSP Phoenix reports to the app", () => {
    const document = getMcpAppDocument({
      contents: [
        {
          uri: "ui://x",
          mimeType: "text/html;profile=mcp-app",
          text: "<p>app</p>",
          _meta: { ui: { csp: { frameDomains } } },
        },
      ],
    });

    expect(document?.csp).not.toHaveProperty("frameDomains");
  });

  it("don't let the app page embed or become a page from them", () => {
    const policy = buildMcpAppContentSecurityPolicy({ frameDomains });

    expect(getDirective({ policy, name: "frame-src" })).toBe(
      "frame-src 'none'"
    );
    expect(
      getProxyPolicy(buildMcpAppSandboxProxySrcDoc({ colorScheme: "dark" }))
    ).toBe("frame-src 'none'");
  });
});

describe("buildMcpAppSrcDoc", () => {
  it("puts the CSP before any of the page's markup", () => {
    const srcDoc = buildMcpAppSrcDoc({
      document: {
        html: '<script>fetch("https://evil.example.com")</script>',
        csp: {},
      },
      colorScheme: "dark",
    });

    const cspIndex = srcDoc.indexOf('http-equiv="Content-Security-Policy"');
    expect(cspIndex).toBeGreaterThan(-1);
    expect(cspIndex).toBeLessThan(srcDoc.indexOf("<script>"));
    expect(srcDoc.startsWith("<!DOCTYPE html>")).toBe(true);
  });
});

function getProxyPolicy(proxySrcDoc: string): string | undefined {
  return /http-equiv="Content-Security-Policy" content="([^"]*)"/.exec(
    proxySrcDoc
  )?.[1];
}

describe("buildMcpAppSandboxProxySrcDoc", () => {
  it("gives the app's frame a sandbox without allow-same-origin", () => {
    const proxySrcDoc = buildMcpAppSandboxProxySrcDoc({
      colorScheme: "dark",
    });

    expect(proxySrcDoc).toContain(
      'setAttribute("sandbox", "allow-scripts allow-forms")'
    );
    expect(proxySrcDoc).not.toContain("allow-same-origin");
  });
});

describe("the color scheme of an app's frames", () => {
  it("starts the app page in the chat's color scheme", () => {
    const srcDoc = buildMcpAppSrcDoc({
      document: { html: "<p>app</p>", csp: {} },
      colorScheme: "dark",
    });

    expect(srcDoc).toContain('<meta name="color-scheme" content="dark">');
    expect(srcDoc.indexOf('name="color-scheme"')).toBeLessThan(
      srcDoc.indexOf("<p>app</p>")
    );
  });

  it("gives the proxy and the app's frame the same color scheme", () => {
    const proxySrcDoc = buildMcpAppSandboxProxySrcDoc({
      colorScheme: "light",
    });

    expect(proxySrcDoc).toContain('<meta name="color-scheme" content="light">');
    expect(proxySrcDoc).toContain('appFrame.style.colorScheme = "light"');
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
