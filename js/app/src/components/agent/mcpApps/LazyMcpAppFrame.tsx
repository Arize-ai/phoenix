import { lazy, Suspense, type ComponentProps } from "react";

import { Loading } from "@phoenix/components/core";

/**
 * The MCP Apps bridge is a sizable chunk, so it loads only once a transcript
 * shows an app.
 */
const McpAppFrame = lazy(async () => {
  const module = await import("./McpAppFrame");
  return { default: module.McpAppFrame };
});

export function LazyMcpAppFrame(props: ComponentProps<typeof McpAppFrame>) {
  return (
    <Suspense fallback={<Loading message="Loading app" size="S" />}>
      <McpAppFrame {...props} />
    </Suspense>
  );
}
