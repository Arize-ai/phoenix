import { traceTool } from "@arizeai/phoenix-otel";
import type { ScalekitClient } from "@scalekit-sdk/node";

type ExecuteToolParams = Parameters<
  ScalekitClient["actions"]["executeTool"]
>[0];

export function createTracedToolExecutor(
  actions: Pick<ScalekitClient["actions"], "executeTool">,
) {
  return (params: ExecuteToolParams) =>
    traceTool(
      (toolParams: ExecuteToolParams) => actions.executeTool(toolParams),
      { name: params.toolName },
    )(params);
}
