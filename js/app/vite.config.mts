import { resolve } from "path";
import { lezer } from "@lezer/generator/rollup";
import react from "@vitejs/plugin-react";
// Uncomment below to visualize the bundle size after running the build command, also uncomment plugins.push(visualizer());
// import { visualizer } from "rollup-plugin-visualizer";
/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import reactFallbackThrottlePlugin from "vite-plugin-react-fallback-throttle";
import relay from "vite-plugin-relay";

import { backendProxyPlugin } from "./vite/backendProxyPlugin.mts";
import { reactDevtoolsMcpPlugin } from "./vite/reactDevtoolsMcpPlugin.mts";

// We default to not exporting source maps since the JS bundle gets added to the python package.
// We however want to enable source maps on the containers for debugging purposes.
const enableSourceMap = process.env.PHOENIX_ENABLE_SOURCE_MAP === "True";

const appEntry = resolve(import.meta.dirname, "src/index.tsx");

export default defineConfig(({ mode }) => {
  const plugins = [
    // disable react's built-in 300ms suspense fallback timer
    // without this build plugin we see a 300ms delay on most UI interactions
    reactFallbackThrottlePlugin(),
    react({
      jsxImportSource: "@emotion/react",
      compiler: { panicThreshold: "none", target: "19" },
    }),
    relay,
    lezer(),
    // dev server only: exposes React tools to Chrome DevTools MCP
    reactDevtoolsMcpPlugin({ entry: appEntry }),
  ];
  if (mode === "ui-only") {
    const backendUrl = process.env.PHOENIX_BACKEND_URL;
    if (!backendUrl) {
      throw new Error(
        "PHOENIX_BACKEND_URL must be set to the URL of the Phoenix server to run the UI against, e.g. PHOENIX_BACKEND_URL=https://phoenix.example.com pnpm dev:ui-only"
      );
    }
    plugins.push(backendProxyPlugin({ backendUrl }));
  }
  // Uncomment below to visualize the bundle size after running the build command also uncomment import { visualizer } from "rollup-plugin-visualizer";
  // plugins.push(visualizer());
  return {
    // Use a relative base so lazy-loaded chunk deps (__vite__mapDeps) resolve
    // relative to the importing module's URL instead of being baked in as
    // absolute "/assets/..." paths. This lets the bundle work when Phoenix is
    // served under a path prefix (PHOENIX_HOST_ROOT_PATH, e.g. "/phoenix")
    // behind a reverse proxy. The server's index.html template handles the
    // prefix for entry assets via `basename`; this handles everything loaded
    // from within the JS bundle. See https://github.com/Arize-ai/phoenix/issues/15178
    base: "./",
    root: resolve(import.meta.dirname, "src"),
    plugins,
    publicDir: resolve(import.meta.dirname, "static"),
    server: {
      port: parseInt(process.env.VITE_PORT || "5173"),
      // Fail fast instead of silently picking another port. The Phoenix
      // server is told the Vite port up front (--dev-vite-port), so an
      // auto-assigned port would cause a mismatch.
      strictPort: true,
      warmup: {
        clientFiles: ["./index.tsx", "./App.tsx", "./Routes.tsx"],
      },
      headers: {
        // Prevent browser caching during development to ensure fresh assets
        // after code changes. This fixes 304 responses causing stale files.
        "Cache-Control": "no-store",
      },
    },
    preview: {
      port: 6006,
    },
    // execute_browser_action's JSSandboxWorker must emit as an ES module chunk (hashed
    // .js), not a copied .ts asset. `type: "module"` Workers require this.
    worker: {
      format: "es" as const,
    },
    resolve: {
      alias: {
        "@phoenix": resolve(import.meta.dirname, "src"),
        "@codemirror/state": resolve(
          import.meta.dirname,
          "./node_modules/@codemirror/state/dist/index.cjs"
        ),
      },
    },
    test: {
      include: ["../__tests__/*.test.{ts,tsx}", "**/__tests__/*.test.{ts,tsx}"],
      exclude: ["../node_modules/**"],
      environment: "jsdom",
      setupFiles: [resolve(import.meta.dirname, "./vitest.setup.ts")],
      globals: true,
      server: {
        deps: {
          // codemirror-json-schema ships ESM with extensionless relative
          // imports that Node's resolver rejects when externalized
          //
          // The @codemirror/* packages are inlined so the `@codemirror/state`
          // alias above applies to their imports too. Externalized, they load
          // the ESM build while the app loads the CJS one, and the resulting
          // second copy of @codemirror/state breaks every instanceof check.
          // The pattern matches resolved file paths, so it cannot be anchored.
          inline: ["codemirror-json-schema", /@codemirror\//, /@uiw\//],
        },
      },
    },
    build: {
      manifest: true,
      outDir: resolve(import.meta.dirname, "../../src/phoenix/server/static"),
      emptyOutDir: true,
      sourcemap: enableSourceMap,
      rolldownOptions: {
        input: appEntry,
        output: {
          codeSplitting: {
            groups: [
              {
                name: "vendor-codemirror",
                test: /codemirror/,
              },
              {
                name: "vendor-recharts",
                test: /recharts/,
              },
              {
                name: "vendor-shiki",
                test: /shiki/,
              },
              {
                name: "vendor-ai-sdk-react",
                test: /@ai-sdk\/react|\/node_modules\/ai\//,
              },
              {
                name: "vendor-streamdown",
                test: /streamdown/,
              },
              // Catch-all for remaining node_modules. The MCP Apps SDK is left
              // out so it stays in the lazily loaded chunk of its only importer.
              {
                name: "vendor",
                test: /node_modules(?!.*@modelcontextprotocol)/,
              },
            ],
          },
        },
      },
    },
  };
});
