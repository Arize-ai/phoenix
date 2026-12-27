import { ArizeExporter } from "@mastra/arize";
import { Observability } from "@mastra/observability";

const collectorEndpoint = (
  process.env.PHOENIX_COLLECTOR_ENDPOINT ?? "http://localhost:6006"
).replace(/\/+$/, "");
// ArizeExporter posts to the URL as given and does not add the OTLP path.
const tracesUrl = collectorEndpoint.endsWith("/v1/traces")
  ? collectorEndpoint
  : `${collectorEndpoint}/v1/traces`;
const projectName = process.env.PHOENIX_PROJECT_NAME ?? "mastra-service";

export const observability = new Observability({
  configs: {
    default: {
      serviceName: projectName,
      exporters: [
        new ArizeExporter({
          endpoint: tracesUrl,
          apiKey: process.env.PHOENIX_API_KEY,
          projectName,
        }),
      ],
    },
  },
});
